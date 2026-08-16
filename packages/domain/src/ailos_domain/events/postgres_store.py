"""Postgres append-only EventStore (DATABASE_SCHEMA §1 + §11 projections)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.projections import project_event
from ailos_domain.events.store import EventMutationError


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value).replace("Z", "+00:00")
    return datetime.fromisoformat(text)


def _row_to_envelope(row: dict[str, Any]) -> EventEnvelope:
    eid = row["event_id"]
    sid = row["student_id"]
    return EventEnvelope(
        event_id=eid if isinstance(eid, UUID) else UUID(str(eid)),
        event_type=row["event_type"],
        occurred_at=_parse_dt(row["occurred_at"]),
        student_id=sid if isinstance(sid, UUID) else UUID(str(sid)),
        producer_context=row["producer_context"],
        schema_version=row["schema_version"],
        payload=dict(row["payload"] or {}),
        session_id=row.get("session_id"),
        task_id=row.get("task_id"),
        content_refs=dict(row["content_refs"]) if row.get("content_refs") else None,
        causation_id=row.get("causation_id"),
        correlation_id=row.get("correlation_id"),
    )


class PostgresEventStore:
    """Persistent learning_event log. UPDATE/DELETE raise EventMutationError."""

    def __init__(self, dsn: str, *, conn: psycopg.Connection | None = None) -> None:
        self._dsn = dsn
        self._owned = conn is None
        # autocommit=True so reads do not leave an open outer txn that nests
        # append's transaction() into an uncommitted savepoint.
        self._conn = conn or psycopg.connect(
            dsn, row_factory=dict_row, autocommit=True
        )

    def close(self) -> None:
        if self._owned and self._conn is not None and not self._conn.closed:
            self._conn.close()

    def __enter__(self) -> PostgresEventStore:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def append(self, event: EventEnvelope) -> bool:
        existing = self.get(event.event_id)
        if existing is not None:
            if existing != event:
                raise EventMutationError(
                    f"event_id {event.event_id} already stored with different content"
                )
            return False
        with self._conn.transaction():
            self._conn.execute(
                """
                INSERT INTO learning_event (
                    event_id, event_type, occurred_at, student_id,
                    session_id, task_id, producer_context, schema_version,
                    payload, content_refs, causation_id, correlation_id
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                """,
                (
                    event.event_id,
                    event.event_type,
                    event.occurred_at,
                    event.student_id,
                    event.session_id,
                    event.task_id,
                    event.producer_context,
                    event.schema_version,
                    Jsonb(dict(event.payload)),
                    Jsonb(dict(event.content_refs)) if event.content_refs else None,
                    event.causation_id,
                    event.correlation_id,
                ),
            )
            project_event(self._conn, event)
        return True

    def get(self, event_id: UUID) -> EventEnvelope | None:
        row = self._conn.execute(
            "SELECT * FROM learning_event WHERE event_id = %s",
            (event_id,),
        ).fetchone()
        return _row_to_envelope(row) if row else None

    def list_all(self) -> tuple[EventEnvelope, ...]:
        rows = self._conn.execute(
            "SELECT * FROM learning_event ORDER BY occurred_at ASC, event_id ASC"
        ).fetchall()
        return tuple(_row_to_envelope(r) for r in rows)

    def list_for_student(self, student_id: UUID) -> tuple[EventEnvelope, ...]:
        rows = self._conn.execute(
            """
            SELECT * FROM learning_event
            WHERE student_id = %s
            ORDER BY occurred_at ASC, event_id ASC
            """,
            (student_id,),
        ).fetchall()
        return tuple(_row_to_envelope(r) for r in rows)

    def update(self, *_args: object, **_kwargs: object) -> None:
        raise EventMutationError("learning_event is append-only; UPDATE forbidden")

    def delete(self, *_args: object, **_kwargs: object) -> None:
        raise EventMutationError("learning_event is append-only; DELETE forbidden")

    def fetch_mastery_p_know(
        self, *, student_id: UUID, knowledge_point_id: str
    ) -> float | None:
        row = self._conn.execute(
            """
            SELECT p_know FROM mastery_state
            WHERE student_id = %s AND knowledge_point_id = %s
            """,
            (student_id, knowledge_point_id),
        ).fetchone()
        if row is None:
            return None
        return float(row["p_know"])
