"""TP-25 domain-side Postgres EventStore interface parity (when DSN present)."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest

from ailos_domain.events import EventEnvelope, PostgresEventStore, replay_twice_consistent
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.testing.pg_guard import guarded_drop_schema_public

_DSN = os.environ.get("AILOS_DATABASE_URL", "").strip() or None
_MIGRATIONS = (
    Path(__file__).resolve().parents[3] / "apps" / "api" / "migrations"
)

pytestmark = pytest.mark.skipif(
    _DSN is None, reason="AILOS_DATABASE_URL required for Postgres EventStore tests"
)


def _apply_migrations(dsn: str) -> None:
    with psycopg.connect(dsn, autocommit=False) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version text PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        done = {
            r[0]
            for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }
        for path in sorted(_MIGRATIONS.glob("*.sql")):
            version = path.stem
            if version in done:
                continue
            with conn.transaction():
                conn.execute(path.read_text(encoding="utf-8"))
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)", (version,)
                )
        conn.commit()


@pytest.fixture()
def store() -> PostgresEventStore:
    assert _DSN is not None
    with psycopg.connect(_DSN, autocommit=True) as conn:
        guarded_drop_schema_public(conn)
        conn.execute("CREATE SCHEMA public")
    _apply_migrations(_DSN)
    s = PostgresEventStore(_DSN)
    try:
        yield s
    finally:
        s.close()


def test_postgres_store_append_idempotent(store: PostgresEventStore) -> None:
    eid = uuid4()
    event = EventEnvelope.create(
        event_type="EmotionStateUpdated",
        student_id=STUDENT_A_ID,
        producer_context="emotion-rule:v1",
        payload={
            "source": "rule",
            "dims": {
                "confidence": 0.5,
                "frustration": 0.4,
                "anxiety": 0.3,
                "boredom": 0.2,
                "engagement": 0.6,
            },
        },
        event_id=eid,
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
        causation_id=uuid4(),
        correlation_id=uuid4(),
    )
    assert store.append(event) is True
    assert store.append(event) is False
    assert len(store.list_for_student(STUDENT_A_ID)) == 1
    assert replay_twice_consistent(store, STUDENT_A_ID)
