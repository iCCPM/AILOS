"""TP-03: append-only event store, idempotent append, consistent replay (T-D1)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from ailos_domain.events import (
    EventEnvelope,
    EventMutationError,
    GuardedLlm,
    InMemoryEventStore,
    LlmMustNotBeCalledError,
    replay,
    replay_twice_consistent,
)
from ailos_domain.fixtures import STUDENT_A_ID, STUDENT_B_ID


def _evt(
    *,
    student_id: UUID = STUDENT_A_ID,
    event_type: str = "GoalCreated",
    event_id: UUID | None = None,
    payload: dict | None = None,
    occurred_at: datetime | None = None,
) -> EventEnvelope:
    return EventEnvelope.create(
        event_type=event_type,
        student_id=student_id,
        producer_context="test",
        payload=payload or {"title": "demo"},
        event_id=event_id,
        occurred_at=occurred_at or datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )


def test_append_is_idempotent_on_event_id() -> None:
    store = InMemoryEventStore()
    event_id = uuid4()
    first = _evt(event_id=event_id)
    assert store.append(first) is True
    assert store.append(first) is False
    assert len(store.list_all()) == 1


def test_append_rejects_conflicting_payload_for_same_id() -> None:
    store = InMemoryEventStore()
    event_id = uuid4()
    store.append(_evt(event_id=event_id, payload={"a": 1}))
    with pytest.raises(EventMutationError):
        store.append(_evt(event_id=event_id, payload={"a": 2}))


def test_update_and_delete_forbidden() -> None:
    store = InMemoryEventStore()
    with pytest.raises(EventMutationError):
        store.update()
    with pytest.raises(EventMutationError):
        store.delete()


def test_replay_twice_consistent_empty_and_with_events() -> None:
    store = InMemoryEventStore()
    assert replay_twice_consistent(store, STUDENT_A_ID)

    store.append(_evt(event_id=uuid4(), event_type="GoalCreated"))
    store.append(
        _evt(
            event_id=uuid4(),
            event_type="TaskCompleted",
            payload={"task_id": "t1"},
            occurred_at=datetime(2026, 8, 16, 12, 1, tzinfo=UTC),
        )
    )
    assert replay_twice_consistent(store, STUDENT_A_ID)
    first = replay(store, STUDENT_A_ID)
    second = replay(store, STUDENT_A_ID)
    assert first == second
    assert first.applied_count == 2


def test_replay_isolates_students() -> None:
    store = InMemoryEventStore()
    store.append(_evt(student_id=STUDENT_A_ID, payload={"who": "a"}))
    store.append(_evt(student_id=STUDENT_B_ID, event_id=uuid4(), payload={"who": "b"}))
    a_state = replay(store, STUDENT_A_ID)
    b_state = replay(store, STUDENT_B_ID)
    assert a_state.applied_count == 1
    assert b_state.applied_count == 1
    assert a_state.fingerprint() != b_state.fingerprint()


def test_replay_ignores_ai_raw_and_rejected_proposals() -> None:
    store = InMemoryEventStore()
    rejected_id = uuid4()
    store.append(
        _evt(
            event_id=rejected_id,
            event_type="AIProposalRejected",
            payload={"ai_raw": "I think mastery is 0.99", "reason": "schema"},
        )
    )
    store.append(
        _evt(
            event_id=uuid4(),
            event_type="AIProposalCommitted",
            payload={
                "ai_raw": "ignore me",
                "committed": {"note": "linked"},
            },
            occurred_at=datetime(2026, 8, 16, 12, 2, tzinfo=UTC),
        )
    )
    state = replay(store, STUDENT_A_ID)
    assert rejected_id in state.ignored_ai_event_ids
    assert state.committed_facts == {"note": "linked"}
    assert "ai_raw" not in str(state.committed_facts)


def test_replay_does_not_call_llm() -> None:
    store = InMemoryEventStore()
    store.append(_evt())
    llm = GuardedLlm()
    state = replay(store, STUDENT_A_ID, llm=llm)
    assert state.applied_count == 1
    assert llm.calls == 0
    with pytest.raises(LlmMustNotBeCalledError):
        llm.complete("should fail if ever used")


def test_envelope_requires_timezone_aware_occurred_at() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        EventEnvelope(
            event_id=uuid4(),
            event_type="GoalCreated",
            occurred_at=datetime(2026, 8, 16, 12, 0),
            student_id=STUDENT_A_ID,
            producer_context="test",
            schema_version="1",
            payload={},
        )


def test_envelope_to_record_has_schema_columns() -> None:
    record = _evt().to_record()
    required = {
        "event_id",
        "event_type",
        "occurred_at",
        "student_id",
        "producer_context",
        "schema_version",
        "payload",
        "causation_id",
        "correlation_id",
    }
    assert required.issubset(record.keys())
