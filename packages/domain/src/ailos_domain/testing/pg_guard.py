"""Postgres destructive-SQL guard + pytest temp-DB isolation (TP-39).

DROP SCHEMA / DROP DATABASE / TRUNCATE may only target ``ailos_test_*``.
Both ``packages/domain`` and ``apps/api`` test suites share this module.
"""

from __future__ import annotations

import atexit
import os
import re
from collections.abc import Callable, Sequence
from uuid import uuid4

TEST_DB_PREFIX = "ailos_test_"
_TEST_DB_RE = re.compile(r"^ailos_test_[A-Za-z0-9_]+$")

DEV_DSN_ENV = "AILOS_DATABASE_URL_DEV"
TEST_DB_ENV = "AILOS_PG_TEST_DB"
ISOLATED_FLAG = "AILOS_PG_ISOLATED"
CANARY_WRITTEN_ENV = "AILOS_PG_CANARY_WRITTEN"

CANARY_PROFILE_ID = "profile-tp39-canary"
CANARY_DISPLAY_NAME = "TP-39 canary (keep)"
CANARY_MODEL_ID = "tp39-canary-v1"


class PgGuardError(RuntimeError):
    """Raised when a test tries to destroy a non-isolated database."""


def database_name(dsn: str) -> str:
    path = dsn.rsplit("/", 1)[-1]
    return path.split("?", 1)[0]


def replace_database_name(dsn: str, database: str) -> str:
    """Swap the path database name in a postgres URL."""
    if "://" not in dsn:
        raise ValueError("invalid DSN")
    scheme, rest = dsn.split("://", 1)
    if "/" not in rest:
        return f"{scheme}://{rest}/{database}"
    head, _old = rest.rsplit("/", 1)
    return f"{scheme}://{head}/{database}"


def assert_test_database_name(name: str, *, action: str) -> None:
    """Fail fast unless *name* is an ``ailos_test_*`` isolated database."""
    if _TEST_DB_RE.fullmatch(name):
        return
    raise PgGuardError(
        f"refusing {action} on non-test database {name!r}; "
        f"target must match {TEST_DB_PREFIX}*"
    )


def assert_dsn_is_test_database(dsn: str, *, action: str) -> None:
    assert_test_database_name(database_name(dsn), action=action)


def current_database(conn: object) -> str:
    row = conn.execute("SELECT current_database()").fetchone()  # type: ignore[attr-defined]
    if row is None:
        raise PgGuardError("could not read current_database()")
    return str(row[0])


def guarded_drop_schema_public(conn: object) -> None:
    """DROP SCHEMA public CASCADE — only on ``ailos_test_*``."""
    name = current_database(conn)
    assert_test_database_name(name, action="DROP SCHEMA public CASCADE")
    conn.execute("DROP SCHEMA IF EXISTS public CASCADE")  # type: ignore[attr-defined]


def guarded_truncate(conn: object, tables: Sequence[str]) -> None:
    """TRUNCATE listed tables — only on ``ailos_test_*``."""
    name = current_database(conn)
    assert_test_database_name(name, action="TRUNCATE")
    ident_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
    quoted: list[str] = []
    for table in tables:
        if not ident_re.fullmatch(table):
            raise PgGuardError(f"refusing TRUNCATE of unsafe table name {table!r}")
        quoted.append(f'"{table}"')
    if not quoted:
        return
    conn.execute("TRUNCATE " + ", ".join(quoted))  # type: ignore[attr-defined]


def guarded_drop_database(admin_conn: object, db_name: str) -> None:
    """DROP DATABASE — only if *db_name* matches ``ailos_test_*``."""
    assert_test_database_name(db_name, action="DROP DATABASE")
    admin_conn.execute(f'DROP DATABASE IF EXISTS "{db_name}"')  # type: ignore[attr-defined]


def guarded_create_database(admin_conn: object, db_name: str) -> None:
    assert_test_database_name(db_name, action="CREATE DATABASE")
    admin_conn.execute(f'CREATE DATABASE "{db_name}"')  # type: ignore[attr-defined]


def write_dev_canary(dev_dsn: str) -> bool:
    """Insert a non-test-marker model_profile on the development database.

    Returns True when the row is present (inserted or already there).
    Missing ``model_profile`` table (empty CI cluster) skips the canary.
    """
    import psycopg
    from psycopg.errors import UndefinedTable

    try:
        with psycopg.connect(dev_dsn) as conn:
            conn.execute(
                """
                INSERT INTO model_profile (
                    profile_id, display_name, provider, model_id, endpoint, api_key_ref
                ) VALUES (%s, %s, 'stub', %s, NULL, NULL)
                ON CONFLICT (profile_id) DO NOTHING
                """,
                (CANARY_PROFILE_ID, CANARY_DISPLAY_NAME, CANARY_MODEL_ID),
            )
            conn.commit()
    except UndefinedTable:
        os.environ[CANARY_WRITTEN_ENV] = "0"
        return False
    except Exception:
        os.environ[CANARY_WRITTEN_ENV] = "0"
        return False
    os.environ[CANARY_WRITTEN_ENV] = "1"
    return True


def assert_dev_canary_alive(dev_dsn: str) -> None:
    """Session-end AC: development DB still holds the TP-39 canary row."""
    if os.environ.get(CANARY_WRITTEN_ENV) != "1":
        return
    import psycopg

    name = database_name(dev_dsn)
    with psycopg.connect(dev_dsn) as conn:
        row = conn.execute(
            "SELECT profile_id FROM model_profile WHERE profile_id = %s",
            (CANARY_PROFILE_ID,),
        ).fetchone()
    assert row is not None, (
        f"TP-39 canary {CANARY_PROFILE_ID!r} missing from development "
        f"database {name!r} — a test destroyed non-test data"
    )
    print(
        f"TP-39 canary ok: {CANARY_PROFILE_ID} still on development database {name}",
        flush=True,
    )


def bootstrap_isolated_database(
    *,
    migrate: Callable[[str], None] | None = None,
) -> None:
    """Redirect ``AILOS_DATABASE_URL`` to a fresh ``ailos_test_<uuid>`` database."""
    if os.environ.get(ISOLATED_FLAG) == "1":
        return
    original = os.environ.get("AILOS_DATABASE_URL", "").strip()
    if not original:
        return

    if re.search(r"/ailos_test_[0-9a-fA-F]+(?:\?|$)", original):
        saved = os.environ.get(DEV_DSN_ENV, "").strip()
        if saved:
            original = saved
            os.environ["AILOS_DATABASE_URL"] = saved
        else:
            # Last resort: strip back to a conventional owner DB name.
            original = replace_database_name(original, "ailos")
            os.environ["AILOS_DATABASE_URL"] = original

    import psycopg

    write_dev_canary(original)

    test_db = f"{TEST_DB_PREFIX}{uuid4().hex[:12]}"
    assert_test_database_name(test_db, action="CREATE DATABASE")
    try:
        with psycopg.connect(original, autocommit=True) as conn:
            guarded_create_database(conn, test_db)
    except Exception as exc:
        raise RuntimeError(
            "TP-39 PG isolation requires CREATEDB on the AILOS_DATABASE_URL role "
            f"to create a temporary database (got {type(exc).__name__})"
        ) from exc

    test_dsn = replace_database_name(original, test_db)
    os.environ[DEV_DSN_ENV] = original
    os.environ[TEST_DB_ENV] = test_db
    os.environ["AILOS_DATABASE_URL"] = test_dsn
    os.environ[ISOLATED_FLAG] = "1"

    if migrate is not None:
        try:
            migrate(test_dsn)
        except Exception:
            pass

    atexit.register(teardown_isolated_database)


def teardown_isolated_database() -> None:
    if os.environ.get(ISOLATED_FLAG) != "1":
        return
    original = os.environ.get(DEV_DSN_ENV, "").strip()
    test_db = os.environ.get(TEST_DB_ENV, "").strip()
    os.environ[ISOLATED_FLAG] = "0"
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
            guarded_drop_database(conn, test_db)
    except Exception:
        pass
    os.environ["AILOS_DATABASE_URL"] = original
