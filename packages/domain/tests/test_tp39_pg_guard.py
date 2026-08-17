"""TP-39: PG destructive-SQL guard + temp-DB isolation + dev canary."""

from __future__ import annotations

import os

import pytest

from ailos_domain.testing.pg_guard import (
    CANARY_PROFILE_ID,
    CANARY_WRITTEN_ENV,
    DEV_DSN_ENV,
    ISOLATED_FLAG,
    TEST_DB_PREFIX,
    PgGuardError,
    assert_dev_canary_alive,
    assert_dsn_is_test_database,
    assert_test_database_name,
    database_name,
    guarded_drop_schema_public,
)


def test_pg_guard_refuses_drop_on_development_database_name() -> None:
    """Fail-fast demo: non-test DB name is rejected and printed."""
    with pytest.raises(PgGuardError, match="ailos") as exc:
        assert_test_database_name("ailos", action="DROP SCHEMA public CASCADE")
    assert "ailos" in str(exc.value)
    assert TEST_DB_PREFIX in str(exc.value)

    with pytest.raises(PgGuardError, match="postgres"):
        assert_dsn_is_test_database(
            "postgresql://ailos:ailos@localhost:54329/postgres",
            action="DROP DATABASE",
        )


def test_pg_guard_allows_isolated_test_database_name() -> None:
    assert_test_database_name("ailos_test_deadbeef12", action="DROP SCHEMA public CASCADE")
    assert_dsn_is_test_database(
        "postgresql://ailos:ailos@localhost:54329/ailos_test_abc123",
        action="TRUNCATE",
    )


@pytest.mark.skipif(
    not os.environ.get("AILOS_DATABASE_URL", "").strip(),
    reason="AILOS_DATABASE_URL required",
)
def test_domain_pg_suite_uses_temp_database() -> None:
    """Deliverable B: domain pytest is redirected to ailos_test_*."""
    assert os.environ.get(ISOLATED_FLAG) == "1"
    current = os.environ["AILOS_DATABASE_URL"]
    dev = os.environ.get(DEV_DSN_ENV, "")
    assert database_name(current).startswith(TEST_DB_PREFIX)
    assert database_name(dev)
    assert not database_name(dev).startswith(TEST_DB_PREFIX)
    assert database_name(current) != database_name(dev)


@pytest.mark.skipif(
    not os.environ.get(DEV_DSN_ENV, "").strip(),
    reason="isolation bootstrap did not capture DEV DSN",
)
def test_guard_refuses_drop_schema_on_live_development_connection() -> None:
    """Fail-fast demo against the real development DSN (no DROP executed)."""
    import psycopg

    dev = os.environ[DEV_DSN_ENV]
    dev_name = database_name(dev)
    assert not dev_name.startswith(TEST_DB_PREFIX)
    with psycopg.connect(dev, autocommit=True) as conn:
        with pytest.raises(PgGuardError, match=dev_name):
            guarded_drop_schema_public(conn)


@pytest.mark.skipif(
    os.environ.get(CANARY_WRITTEN_ENV) != "1",
    reason="canary not written (dev has no model_profile table)",
)
def test_tp39_dev_canary_profile_survives() -> None:
    """Ultimate AC: development model_profile canary still present mid-suite."""
    import psycopg

    dev = os.environ[DEV_DSN_ENV]
    assert_dev_canary_alive(dev)
    with psycopg.connect(dev) as conn:
        row = conn.execute(
            "SELECT display_name, model_id FROM model_profile WHERE profile_id = %s",
            (CANARY_PROFILE_ID,),
        ).fetchone()
    assert row is not None
    assert row[1] == "tp39-canary-v1"
