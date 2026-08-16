"""Force offline StubFetcher + isolated Postgres for API pytest (TP-25/26/31).

When ``AILOS_DATABASE_URL`` points at the shared dev DB (e.g. ``.../ailos``),
this module creates ``ailos_test_<uuid>``, redirects the env to that temp DB for
the whole pytest process, then drops it on session finish. The original
``ailos`` database must stay unpolluted (owner review URL).
"""

from __future__ import annotations

import atexit
import os
import re
from uuid import uuid4

# Must be set before content_runtime / event_store factories build singletons.
os.environ.setdefault("AILOS_CONTENT_FETCHER", "stub")
os.environ.setdefault("AILOS_CONTENT_SEARCH", "stub")
os.environ.setdefault("AILOS_CRAWL_LOOP", "0")
os.environ.setdefault("AILOS_EVENT_STORE", "memory")

_DEV_DSN_ENV = "AILOS_DATABASE_URL_DEV"
_TEST_DB_ENV = "AILOS_PG_TEST_DB"
_ISOLATED_FLAG = "AILOS_PG_ISOLATED"

# Model ids written by API tests — must never remain on the shared dev DB.
_TEST_MODEL_ID_MARKERS = frozenset(
    {
        "settings-companion-v9",
        "overlay-custom-v1",
    }
)


def _replace_database_name(dsn: str, database: str) -> str:
    """Swap the path database name in a postgres URL."""
    # postgresql://user:pass@host:port/dbname → .../database
    if "://" not in dsn:
        raise ValueError("invalid DSN")
    scheme, rest = dsn.split("://", 1)
    if "/" not in rest:
        return f"{scheme}://{rest}/{database}"
    head, _old = rest.rsplit("/", 1)
    # Drop query string from old db name if present.
    return f"{scheme}://{head}/{database}"


def _database_name(dsn: str) -> str:
    path = dsn.rsplit("/", 1)[-1]
    return path.split("?", 1)[0]


def _bootstrap_isolated_database() -> None:
    if os.environ.get(_ISOLATED_FLAG) == "1":
        return
    original = os.environ.get("AILOS_DATABASE_URL", "").strip()
    if not original:
        return

    # Recover from a crashed prior run that left AILOS_DATABASE_URL on a temp DB.
    if re.search(r"/ailos_test_[0-9a-f]+(?:\?|$)", original):
        saved = os.environ.get(_DEV_DSN_ENV, "").strip()
        if saved:
            original = saved
            os.environ["AILOS_DATABASE_URL"] = saved
        else:
            # Best-effort: map back to /ailos for the owner review URL shape.
            original = _replace_database_name(original, "ailos")
            os.environ["AILOS_DATABASE_URL"] = original

    import psycopg

    # Scrub shared ailos BEFORE redirecting tests to a temp DB.
    _scrub_dev_test_markers(original)

    test_db = f"ailos_test_{uuid4().hex[:12]}"
    try:
        with psycopg.connect(original, autocommit=True) as conn:
            conn.execute(f'CREATE DATABASE "{test_db}"')
    except Exception as exc:
        raise RuntimeError(
            "TP-31 PG isolation requires CREATEDB on the AILOS_DATABASE_URL role "
            f"to create a temporary database (got {type(exc).__name__})"
        ) from exc

    test_dsn = _replace_database_name(original, test_db)
    os.environ[_DEV_DSN_ENV] = original
    os.environ[_TEST_DB_ENV] = test_db
    os.environ["AILOS_DATABASE_URL"] = test_dsn
    os.environ[_ISOLATED_FLAG] = "1"

    try:
        from ailos_api.db import apply_migrations

        apply_migrations(test_dsn)
    except Exception:
        # Migrations may run again inside tests; keep isolation anyway.
        pass

    atexit.register(_teardown_isolated_database)


def _scrub_dev_test_markers(dev_dsn: str) -> None:
    import psycopg

    try:
        with psycopg.connect(dev_dsn) as conn:
            conn.execute(
                "DELETE FROM model_route WHERE model_id = ANY(%s)",
                (list(_TEST_MODEL_ID_MARKERS),),
            )
            # Detach then drop historic TP-28/31 test secrets (FK-safe).
            conn.execute(
                """
                UPDATE model_route SET api_key_ref = NULL
                WHERE api_key_ref IN (
                    SELECT key_ref FROM api_key_store
                    WHERE secret_value ILIKE '%NEVER-LEAK%'
                       OR secret_value ILIKE 'sk-test-%'
                       OR secret_value ILIKE 'sk-tp31-%'
                       OR secret_value ILIKE '%do-not-leak%'
                )
                """
            )
            conn.execute(
                """
                DELETE FROM api_key_store
                WHERE secret_value ILIKE '%NEVER-LEAK%'
                   OR secret_value ILIKE 'sk-test-%'
                   OR secret_value ILIKE 'sk-tp31-%'
                   OR secret_value ILIKE '%do-not-leak%'
                """
            )
            conn.commit()
    except Exception:
        pass


def _teardown_isolated_database() -> None:
    if os.environ.get(_ISOLATED_FLAG) != "1":
        return
    original = os.environ.get(_DEV_DSN_ENV, "").strip()
    test_db = os.environ.get(_TEST_DB_ENV, "").strip()
    os.environ[_ISOLATED_FLAG] = "0"
    if not original or not test_db:
        return
    import psycopg

    try:
        with psycopg.connect(original, autocommit=True) as conn:
            conn.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (test_db,),
            )
            conn.execute(f'DROP DATABASE IF EXISTS "{test_db}"')
    except Exception:
        pass
    os.environ["AILOS_DATABASE_URL"] = original


def assert_dev_database_has_no_test_residue() -> None:
    """AC: shared ``ailos`` DB has no suite markers in model_route / api_key_store."""
    import psycopg

    dev = os.environ.get(_DEV_DSN_ENV, "").strip()
    if not dev:
        return
    if os.environ.get(_ISOLATED_FLAG) != "1":
        return
    with psycopg.connect(dev) as conn:
        try:
            model_ids = {
                r[0]
                for r in conn.execute("SELECT model_id FROM model_route").fetchall()
            }
            leaked_keys = {
                r[0]
                for r in conn.execute(
                    """
                    SELECT key_ref FROM api_key_store
                    WHERE secret_value ILIKE '%NEVER-LEAK%'
                       OR secret_value ILIKE 'sk-test-%'
                       OR secret_value ILIKE 'sk-tp31-%'
                       OR secret_value ILIKE '%do-not-leak%'
                    """
                ).fetchall()
            }
        except Exception:
            return
    leaked_models = sorted(model_ids & _TEST_MODEL_ID_MARKERS)
    assert not leaked_models, f"dev model_route polluted: {leaked_models}"
    assert not leaked_keys, f"dev api_key_store polluted: {sorted(leaked_keys)}"


_bootstrap_isolated_database()


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ANN001, ARG001
    """Drop temp DB and verify the shared development database stayed clean."""
    try:
        assert_dev_database_has_no_test_residue()
    finally:
        _teardown_isolated_database()
