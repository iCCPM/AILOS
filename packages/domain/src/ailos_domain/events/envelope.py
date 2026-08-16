"""Learning event envelope — authority: EVENT_MODEL §2 + DATABASE_SCHEMA §1."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

SCHEMA_VERSION = "1"


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    """Immutable event. Compensation requires a new event (EVENT_MODEL §3)."""

    event_id: UUID
    event_type: str
    occurred_at: datetime
    student_id: UUID
    producer_context: str
    schema_version: str
    payload: Mapping[str, Any]
    trace_id: UUID | None = None
    session_id: UUID | None = None
    task_id: UUID | None = None
    content_refs: Mapping[str, Any] | None = None
    causation_id: UUID | None = None
    correlation_id: UUID | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", dict(self.payload))
        if self.content_refs is not None:
            object.__setattr__(self, "content_refs", dict(self.content_refs))
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")

    @staticmethod
    def create(
        *,
        event_type: str,
        student_id: UUID,
        producer_context: str,
        payload: Mapping[str, Any] | None = None,
        event_id: UUID | None = None,
        occurred_at: datetime | None = None,
        schema_version: str = SCHEMA_VERSION,
        trace_id: UUID | None = None,
        session_id: UUID | None = None,
        task_id: UUID | None = None,
        content_refs: Mapping[str, Any] | None = None,
        causation_id: UUID | None = None,
        correlation_id: UUID | None = None,
    ) -> EventEnvelope:
        return EventEnvelope(
            event_id=event_id or uuid4(),
            event_type=event_type,
            occurred_at=occurred_at or _utc_now(),
            student_id=student_id,
            producer_context=producer_context,
            schema_version=schema_version,
            payload=dict(payload or {}),
            trace_id=trace_id,
            session_id=session_id,
            task_id=task_id,
            content_refs=dict(content_refs) if content_refs is not None else None,
            causation_id=causation_id,
            correlation_id=correlation_id,
        )

    def to_record(self) -> dict[str, Any]:
        """Serialize to learning_event column names (DATABASE_SCHEMA §1)."""
        return {
            "event_id": str(self.event_id),
            "event_type": self.event_type,
            "occurred_at": self.occurred_at.isoformat(),
            "student_id": str(self.student_id),
            "session_id": str(self.session_id) if self.session_id else None,
            "task_id": str(self.task_id) if self.task_id else None,
            "producer_context": self.producer_context,
            "schema_version": self.schema_version,
            "payload": dict(self.payload),
            "content_refs": dict(self.content_refs) if self.content_refs else None,
            "causation_id": str(self.causation_id) if self.causation_id else None,
            "correlation_id": str(self.correlation_id) if self.correlation_id else None,
            "trace_id": str(self.trace_id) if self.trace_id else None,
        }
