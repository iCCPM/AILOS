"""TP-39 API: isolation, no-dev-scrub, canary survival."""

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
    database_name,
    guarded_drop_schema_public,
)


@pytest.mark.skipif(
    os.environ.get(CANARY_WRITTEN_ENV) != "1",
    reason="canary not written (dev has no model_profile table)",
)
def test_tp39_dev_canary_profile_survives() -> None:
    """Ultimate AC: owner development DB still has the session canary row."""
    import psycopg

    dev = os.environ[DEV_DSN_ENV]
    assert os.environ.get(ISOLATED_FLAG) == "1"
    assert database_name(os.environ["AILOS_DATABASE_URL"]).startswith(TEST_DB_PREFIX)
    assert_dev_canary_alive(dev)
    with psycopg.connect(dev) as conn:
        row = conn.execute(
            """
            SELECT profile_id, model_id FROM model_profile
            WHERE profile_id = %s
            """,
            (CANARY_PROFILE_ID,),
        ).fetchone()
    assert row is not None
    assert row[0] == CANARY_PROFILE_ID
    assert row[1] == "tp39-canary-v1"


@pytest.mark.skipif(
    not os.environ.get(DEV_DSN_ENV, "").strip(),
    reason="isolation bootstrap did not capture DEV DSN",
)
def test_guard_refuses_drop_schema_on_development_database() -> None:
    """Fail-fast demo: DROP SCHEMA against the live dev DSN is refused."""
    import psycopg

    dev = os.environ[DEV_DSN_ENV]
    name = database_name(dev)
    with psycopg.connect(dev, autocommit=True) as conn:
        with pytest.raises(PgGuardError, match=name):
            guarded_drop_schema_public(conn)
