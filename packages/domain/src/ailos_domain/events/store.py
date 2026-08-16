"""Append-only event store. UPDATE is forbidden (DATABASE_SCHEMA §1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from ailos_domain.events.envelope import EventEnvelope


class EventMutationError(RuntimeError):
    """Raised when callers attempt to mutate an immutable event log."""


class EventStore(Protocol):
    """Shared store interface — InMemory (tests) or Postgres (TP-25)."""

    def append(self, event: EventEnvelope) -> bool:
        """Append event. True if newly stored; False if same id already present."""
        ...

    def get(self, event_id: UUID) -> EventEnvelope | None: ...

    def list_all(self) -> tuple[EventEnvelope, ...]: ...

    def list_for_student(self, student_id: UUID) -> tuple[EventEnvelope, ...]: ...

    def update(self, *_args: object, **_kwargs: object) -> None: ...

    def delete(self, *_args: object, **_kwargs: object) -> None: ...


@dataclass
class InMemoryEventStore:
    """In-process append log. Idempotent on event_id."""

    _events: list[EventEnvelope] = field(default_factory=list)
    _by_id: dict[UUID, EventEnvelope] = field(default_factory=dict)

    def append(self, event: EventEnvelope) -> bool:
        """Append event. Returns True if newly stored; False if same id already present.

        Re-appending an identical event_id is a no-op (idempotent).
        A different payload under the same event_id is rejected.
        """
        existing = self._by_id.get(event.event_id)
        if existing is not None:
            if existing != event:
                raise EventMutationError(
                    f"event_id {event.event_id} already stored with different content"
                )
            return False
        self._events.append(event)
        self._by_id[event.event_id] = event
        return True

    def get(self, event_id: UUID) -> EventEnvelope | None:
        return self._by_id.get(event_id)

    def list_all(self) -> tuple[EventEnvelope, ...]:
        return tuple(self._events)

    def list_for_student(self, student_id: UUID) -> tuple[EventEnvelope, ...]:
        return tuple(e for e in self._events if e.student_id == student_id)

    def update(self, *_args: object, **_kwargs: object) -> None:
        raise EventMutationError("learning_event is append-only; UPDATE forbidden")

    def delete(self, *_args: object, **_kwargs: object) -> None:
        raise EventMutationError("learning_event is append-only; DELETE forbidden")
