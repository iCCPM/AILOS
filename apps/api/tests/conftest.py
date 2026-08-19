"""Force offline StubFetcher + isolated Postgres for API pytest (TP-25/26/31/39).

When ``AILOS_DATABASE_URL`` points at the shared dev DB, this module creates
``ailos_test_<uuid>``, redirects the env for the whole pytest process, then
drops it on session finish. Destructive SQL is guarded (TP-39): never DROP /
TRUNCATE / DELETE against the development database.
"""

from __future__ import annotations

import os

from ailos_domain.testing.pg_guard import (
    DEV_DSN_ENV,
    ISOLATED_FLAG,
    assert_dev_canary_alive,
    bootstrap_isolated_database,
    teardown_isolated_database,
)

# Must be set before content_runtime / event_store factories build singletons.
os.environ.setdefault("AILOS_CONTENT_FETCHER", "stub")
os.environ.setdefault("AILOS_CONTENT_SEARCH", "stub")
os.environ.setdefault("AILOS_CRAWL_LOOP", "0")
os.environ.setdefault("AILOS_EVENT_STORE", "memory")

# Model ids written by API tests — must never remain on the shared dev DB.
_TEST_MODEL_ID_MARKERS = frozenset(
    {
        "settings-companion-v9",
        "overlay-custom-v1",
    }
)


def _migrate(dsn: str) -> None:
    from ailos_api.db import apply_migrations
    from ailos_api.init_p1_student import init_p1_student_a

    apply_migrations(dsn)
    # Isolated pytest DB only — production startup never writes student_profile.
    init_p1_student_a(dsn=dsn)


def assert_dev_database_has_no_test_residue() -> None:
    """AC: shared development DB has no suite markers in model_route / api_key_store."""
    import psycopg

    dev = os.environ.get(DEV_DSN_ENV, "").strip()
    if not dev:
        return
    if os.environ.get(ISOLATED_FLAG) != "1":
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


def _install_test_student_inject() -> None:
    """Memory-only inject for tests that skip lifespan hydrate. Never persist."""
    from ailos_domain.fixtures import STUDENT_A_ID, student_a_profile

    from ailos_api.settings_runtime import SettingsRuntime

    original = SettingsRuntime.__init__

    def _init(self) -> None:
        original(self)
        self.inject_profile(STUDENT_A_ID, student_a_profile())

    SettingsRuntime.__init__ = _init  # type: ignore[method-assign]


bootstrap_isolated_database(migrate=_migrate)
_install_test_student_inject()


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ANN001, ARG001
    """Verify the development database survived, then drop the temp test DB."""
    dev = os.environ.get(DEV_DSN_ENV, "").strip()
    try:
        if dev:
            assert_dev_canary_alive(dev)
        assert_dev_database_has_no_test_residue()
    finally:
        teardown_isolated_database()
