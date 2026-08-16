"""TP-07: Evidence pipeline, weight table, Mastery gate (T-P4)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from ailos_domain.evidence import (
    EVIDENCE_WEIGHTS_V1,
    WEIGHT_TABLE_VERSION,
    EvidencePipeline,
    EvidencePipelineError,
    EvidenceStatus,
    EvidenceType,
    IllegalEvidenceTransition,
    MasteryUpdateForbiddenError,
    assert_may_update_mastery,
    assert_may_update_mastery_competency,
    lookup_weight,
    weight_table_snapshot,
)
from ailos_domain.events import EventEnvelope, InMemoryEventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph


def _source_event(store: InMemoryEventStore, *, event_type: str = "TaskCompleted") -> EventEnvelope:
    event = EventEnvelope.create(
        event_type=event_type,
        student_id=STUDENT_A_ID,
        producer_context="test",
        payload={"task_id": "t1"},
        event_id=uuid4(),
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    store.append(event)
    return event


def _pipeline() -> tuple[EvidencePipeline, InMemoryEventStore]:
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    return EvidencePipeline(store=store, graph=graph), store


def test_weight_table_snapshot_is_pinned() -> None:
    snap = weight_table_snapshot()
    assert snap["version"] == WEIGHT_TABLE_VERSION == "evidence-weights:v1"
    assert snap["weights"] == dict(sorted(EVIDENCE_WEIGHTS_V1.items()))
    assert snap["weights"][EvidenceType.TIME_ON_TASK.value] == 0.0
    assert snap["weights"][EvidenceType.INDEPENDENT_CORRECT.value] == 1.0
    assert snap["weights"][EvidenceType.SCAFFOLDED_CORRECT.value] == 0.35


def test_time_on_task_weight_is_zero() -> None:
    assert lookup_weight("TimeOnTask") == 0.0


def test_caller_cannot_inject_llm_weight() -> None:
    pipe, store = _pipeline()
    src = _source_event(store)
    with pytest.raises(EvidencePipelineError, match="weight must not be supplied"):
        pipe.propose(
            student_id=STUDENT_A_ID,
            source_event_ids=[src.event_id],
            knowledge_point_ids=["ALG-QUAD-L4-formula"],
            competency="apply",
            evidence_type="IndependentCorrect",
            confidence=0.9,
            weight=0.99,
        )


def test_illegal_knowledge_binding_rejected() -> None:
    pipe, store = _pipeline()
    src = _source_event(store)
    with pytest.raises(Exception, match="illegal knowledge binding"):
        pipe.propose(
            student_id=STUDENT_A_ID,
            source_event_ids=[src.event_id],
            knowledge_point_ids=["NOT-A-REAL-KP"],
            competency="recall",
            evidence_type="Failure",
            confidence=0.8,
        )


def test_propose_requires_source_events_in_store() -> None:
    pipe, _store = _pipeline()
    with pytest.raises(EvidencePipelineError, match="append-only store"):
        pipe.propose(
            student_id=STUDENT_A_ID,
            source_event_ids=[uuid4()],
            knowledge_point_ids=["ALG-QUAD-L4-formula"],
            competency="apply",
            evidence_type="IndependentCorrect",
            confidence=0.9,
        )


def test_propose_and_commit_append_evidence_events_only_via_store() -> None:
    pipe, store = _pipeline()
    src = _source_event(store)
    evidence = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-formula"],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.91,
    )
    assert evidence.status == EvidenceStatus.PROPOSED.value
    assert evidence.weight == 1.0
    types = [e.event_type for e in store.list_for_student(STUDENT_A_ID)]
    assert types.count("TaskCompleted") == 1
    assert types.count("EvidenceCreated") == 1

    committed = pipe.commit(evidence.evidence_id)
    assert committed.status == EvidenceStatus.COMMITTED.value
    assert [e.event_type for e in store.list_for_student(STUDENT_A_ID)].count(
        "EvidenceCreated"
    ) == 2


def test_no_commit_must_not_touch_mastery() -> None:
    """AC T-P4: 无 commit 不碰 Mastery / mastery_competency."""
    pipe, store = _pipeline()
    src = _source_event(store)
    proposed = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-disc"],
        competency="analyze",
        evidence_type="ScaffoldedCorrect",
        confidence=0.7,
    )
    mastery_writes: list[str] = []
    competency_writes: list[str] = []

    def fake_mastery_writer(ev: object) -> None:
        assert_may_update_mastery(ev)  # type: ignore[arg-type]
        mastery_writes.append("mastery")

    def fake_competency_writer(ev: object) -> None:
        assert_may_update_mastery_competency(ev)  # type: ignore[arg-type]
        competency_writes.append("competency")

    with pytest.raises(MasteryUpdateForbiddenError):
        fake_mastery_writer(proposed)
    with pytest.raises(MasteryUpdateForbiddenError):
        fake_competency_writer(proposed)
    assert mastery_writes == []
    assert competency_writes == []

    # TaskCompleted alone still does not open the gate.
    with pytest.raises(MasteryUpdateForbiddenError):
        assert_may_update_mastery(proposed)

    committed = pipe.commit(proposed.evidence_id)
    fake_mastery_writer(committed)
    fake_competency_writer(committed)
    assert mastery_writes == ["mastery"]
    assert competency_writes == ["competency"]


def test_illegal_transition_rejected() -> None:
    pipe, store = _pipeline()
    src = _source_event(store)
    evidence = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-formula"],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.9,
    )
    with pytest.raises(IllegalEvidenceTransition):
        pipe.dispute(evidence.evidence_id, reason="too early")


def test_dispute_after_commit_emits_evidence_disputed() -> None:
    pipe, store = _pipeline()
    src = _source_event(store)
    evidence = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-formula"],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.9,
    )
    pipe.commit(evidence.evidence_id)
    disputed = pipe.dispute(evidence.evidence_id, reason="grader error")
    assert disputed.status == EvidenceStatus.DISPUTED.value
    assert any(e.event_type == "EvidenceDisputed" for e in store.list_all())
    with pytest.raises(MasteryUpdateForbiddenError):
        assert_may_update_mastery(disputed)
