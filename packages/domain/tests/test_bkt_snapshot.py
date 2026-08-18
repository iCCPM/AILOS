"""TP-09: standard 4-param BKT + immutable Snapshot on L4 (T-P3 / T-M1)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from ailos_domain.events import EventEnvelope, InMemoryEventStore
from ailos_domain.evidence import (
    EvidencePipeline,
    MasteryUpdateForbiddenError,
)
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.knowledge.grain import resolve_attachment_grain
from ailos_domain.mastery import (
    ALGORITHM_BKT,
    DEFAULT_BKT_PARAMS,
    MasteryServiceError,
    apply_observation_from_evidence,
    bkt_update,
    initial_state,
    on_task_completed,
    take_snapshot,
)

# Golden vector: Corbett–Anderson defaults (0.2 / 0.1 / 0.1 / 0.2).
# Sequence: correct ×3, incorrect, correct ×2 — pinned for T-M1 replay.
_GOLDEN_OBS = (True, True, True, False, True, True)
_GOLDEN_P_KNOW = (
    0.5764705882352941,
    0.8736842105263158,
    0.9719844357976654,
    0.831359791802212,
    0.9611801707353602,
    0.9919943169533928,
)


def test_bkt_golden_observation_sequence() -> None:
    """AC T-M1: fixed-parameter BKT matches pinned golden p_know vector."""
    p = DEFAULT_BKT_PARAMS.p_init
    assert p == pytest.approx(0.2)
    for obs, expected in zip(_GOLDEN_OBS, _GOLDEN_P_KNOW, strict=True):
        p = bkt_update(p, observed_correct=obs, params=DEFAULT_BKT_PARAMS)
        assert p == pytest.approx(expected, abs=1e-12)


def test_bkt_replay_twice_identical() -> None:
    """Deterministic replay of the same observation sequence."""
    def run() -> list[float]:
        p = DEFAULT_BKT_PARAMS.p_init
        out: list[float] = []
        for obs in _GOLDEN_OBS:
            p = bkt_update(p, observed_correct=obs, params=DEFAULT_BKT_PARAMS)
            out.append(p)
        return out

    assert run() == run()


def test_attachment_grain_reuses_tp08_resolve() -> None:
    graph = load_sz_junior_math_graph()
    assert resolve_attachment_grain(graph, "ALG-QUAD-L4-formula") == "l4"
    # ZKS 引用型专题不展开 L4：仍是 l2_fallback 的合法样例。
    assert resolve_attachment_grain(graph, "ZKS-CAP") == "l2_fallback"
    with pytest.raises(Exception, match="must attach to an L4"):
        resolve_attachment_grain(graph, "ALG-QUAD")


def test_initial_state_pins_algorithm_and_grain() -> None:
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        knowledge_point_id="ALG-QUAD-L4-disc",
        graph=graph,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    assert state.key.grain == "l4"
    assert state.algorithm_bkt == ALGORITHM_BKT == "bkt:v1"
    assert state.p_know == pytest.approx(DEFAULT_BKT_PARAMS.p_init)
    assert state.observation_count == 0
    fields = state.to_bkt_fields()
    assert fields["grain"] == "l4"
    assert "mastery" not in fields
    assert "mastery_percent" not in fields


def test_l2_fallback_explicit_when_no_l4() -> None:
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        # ZKS 引用型专题不展开 L4（§4b），仍是 l2_fallback 的合法样例。
        knowledge_point_id="ZKS-CAP",
        graph=graph,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    assert state.key.grain == "l2_fallback"


def test_bkt_update_requires_committed_evidence() -> None:
    graph = load_sz_junior_math_graph()
    store = InMemoryEventStore()
    src = EventEnvelope.create(
        event_type="TaskCompleted",
        student_id=STUDENT_A_ID,
        producer_context="test",
        payload={"task_id": "t1"},
        event_id=uuid4(),
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    store.append(src)
    pipe = EvidencePipeline(store=store, graph=graph)
    proposed = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-formula"],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.9,
    )
    with pytest.raises(MasteryUpdateForbiddenError):
        apply_observation_from_evidence(evidence=proposed, graph=graph)

    committed = pipe.commit(proposed.evidence_id)
    updated, snap = apply_observation_from_evidence(evidence=committed, graph=graph)
    assert updated.key.grain == "l4"
    assert updated.p_know == pytest.approx(_GOLDEN_P_KNOW[0], abs=1e-12)
    assert snap is not None
    assert snap.p_know == updated.p_know
    assert snap.grain == "l4"
    assert snap.algorithm_bkt == "bkt:v1"


def test_task_completed_without_evidence_leaves_mastery_unchanged() -> None:
    """AC T-P3: TaskCompleted alone must not change Mastery (完成 ≠ 掌握)."""
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        knowledge_point_id="ALG-QUAD-L4-formula",
        graph=graph,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    before_p = state.p_know
    before_n = state.observation_count
    snap_before = take_snapshot(state)

    # TaskCompleted event exists, but no Evidence is proposed/committed.
    store = InMemoryEventStore()
    store.append(
        EventEnvelope.create(
            event_type="TaskCompleted",
            student_id=STUDENT_A_ID,
            producer_context="test",
            payload={"task_id": "t-done"},
            event_id=uuid4(),
            occurred_at=datetime(2026, 8, 16, 12, 5, tzinfo=UTC),
        )
    )
    after = on_task_completed(state)

    assert after is state
    assert after.p_know == before_p
    assert after.observation_count == before_n
    snap_after = take_snapshot(after, snapshot_id=snap_before.snapshot_id)
    assert snap_after.p_know == snap_before.p_know
    assert snap_after.observation_count == snap_before.observation_count


def test_snapshot_is_immutable() -> None:
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        knowledge_point_id="ALG-QUAD-L4-concept",
        graph=graph,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    snap = take_snapshot(state)
    with pytest.raises(Exception):
        snap.p_know = 0.99  # type: ignore[misc]
    # Updates produce a new snapshot; prior bytes stay fixed.
    store = InMemoryEventStore()
    src = EventEnvelope.create(
        event_type="QuestionAttempted",
        student_id=STUDENT_A_ID,
        producer_context="test",
        payload={},
        event_id=uuid4(),
        occurred_at=datetime(2026, 8, 16, 12, 10, tzinfo=UTC),
    )
    store.append(src)
    pipe = EvidencePipeline(store=store, graph=graph)
    proposed = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-concept"],
        competency="understand",
        evidence_type="Failure",
        confidence=0.95,
    )
    committed = pipe.commit(proposed.evidence_id)
    updated, snap2 = apply_observation_from_evidence(
        evidence=committed, graph=graph, state=state
    )
    assert snap2 is not None
    assert snap.p_know == pytest.approx(DEFAULT_BKT_PARAMS.p_init)
    assert snap2.p_know != snap.p_know
    assert updated.p_know == snap2.p_know


def test_time_on_task_cannot_drive_bkt() -> None:
    graph = load_sz_junior_math_graph()
    store = InMemoryEventStore()
    src = EventEnvelope.create(
        event_type="StudySessionEnded",
        student_id=STUDENT_A_ID,
        producer_context="test",
        payload={"minutes": 20},
        event_id=uuid4(),
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    store.append(src)
    pipe = EvidencePipeline(store=store, graph=graph)
    proposed = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-concept"],
        competency="recall",
        evidence_type="TimeOnTask",
        confidence=1.0,
    )
    committed = pipe.commit(proposed.evidence_id)
    with pytest.raises(MasteryServiceError, match="zero-weight|neutral"):
        apply_observation_from_evidence(evidence=committed, graph=graph)


def test_evidence_driven_sequence_matches_golden() -> None:
    graph = load_sz_junior_math_graph()
    store = InMemoryEventStore()
    pipe = EvidencePipeline(store=store, graph=graph)
    types = (
        "IndependentCorrect",
        "IndependentCorrect",
        "IndependentCorrect",
        "Failure",
        "IndependentCorrect",
        "IndependentCorrect",
    )
    state = None
    for i, (etype, expected) in enumerate(zip(types, _GOLDEN_P_KNOW, strict=True)):
        src = EventEnvelope.create(
            event_type="QuestionAttempted",
            student_id=STUDENT_A_ID,
            producer_context="test",
            payload={"i": i},
            event_id=uuid4(),
            occurred_at=datetime(2026, 8, 16, 12, i, tzinfo=UTC),
        )
        store.append(src)
        proposed = pipe.propose(
            student_id=STUDENT_A_ID,
            source_event_ids=[src.event_id],
            knowledge_point_ids=["ALG-QUAD-L4-formula"],
            competency="apply",
            evidence_type=etype,
            confidence=0.95,
        )
        committed = pipe.commit(proposed.evidence_id)
        state, snap = apply_observation_from_evidence(
            evidence=committed, graph=graph, state=state
        )
        assert state.p_know == pytest.approx(expected, abs=1e-12)
        assert snap is not None
        assert snap.p_know == pytest.approx(expected, abs=1e-12)
