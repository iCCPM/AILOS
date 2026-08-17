"""Isolated Postgres for domain pytest (TP-39).

Mirrors apps/api: when ``AILOS_DATABASE_URL`` is set, redirect the process to
``ailos_test_<uuid>`` and drop it on session finish. Never DROP SCHEMA on the
development database.
"""

from __future__ import annotations

import os

from ailos_domain.testing.pg_guard import (
    DEV_DSN_ENV,
    assert_dev_canary_alive,
    bootstrap_isolated_database,
    teardown_isolated_database,
)

bootstrap_isolated_database()


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ANN001, ARG001
    dev = os.environ.get(DEV_DSN_ENV, "").strip()
    try:
        if dev:
            assert_dev_canary_alive(dev)
    finally:
        teardown_isolated_database()
