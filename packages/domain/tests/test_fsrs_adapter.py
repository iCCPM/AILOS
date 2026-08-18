"""TP-08: official py-fsrs adapter + L4 grain + committed-Evidence gate (T-F1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fsrs import Rating

from ailos_domain.events import EventEnvelope, InMemoryEventStore
from ailos_domain.evidence import (
    EvidencePipeline,
    MasteryUpdateForbiddenError,
)
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.forgetting import (
    ALGORITHM_FSRS,
    apply_review_from_evidence,
    build_scheduler,
    initial_state,
    new_card,
    resolve_attachment_grain,
    review_card,
)
from ailos_domain.forgetting.service import FsrsServiceError
from ailos_domain.knowledge import load_sz_junior_math_graph

# Official py-fsrs tests/test_basic.py (v6) — interval sequence.
_OFFICIAL_RATINGS_1 = (
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Again,
    Rating.Again,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
)
_OFFICIAL_IVL_HISTORY = [0, 2, 11, 46, 163, 498, 0, 0, 2, 4, 7, 12, 21]

# Official test_memo_state expectations.
_OFFICIAL_MEMO_RATINGS = (
    Rating.Again,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
    Rating.Good,
)
_OFFICIAL_MEMO_IVLS = [0, 0, 1, 3, 8, 21]


def test_official_review_card_interval_history() -> None:
    """AC: reproduce py-fsrs TestPyFSRS.test_review_card interval history."""
    scheduler = build_scheduler()
    card = new_card()
    review_datetime = datetime(2022, 11, 29, 12, 30, 0, 0, tzinfo=UTC)
    ivl_history: list[int] = []
    for rating in _OFFICIAL_RATINGS_1:
        card, _ = review_card(
            scheduler, card, rating, review_datetime=review_datetime
        )
        assert card.last_review is not None
        ivl = (card.due - card.last_review).days
        ivl_history.append(ivl)
        review_datetime = card.due
    assert ivl_history == _OFFICIAL_IVL_HISTORY


def test_official_memo_state_stability_difficulty() -> None:
    """AC: reproduce py-fsrs TestPyFSRS.test_memo_state D/S vectors."""
    scheduler = build_scheduler()
    card = new_card()
    review_datetime = datetime(2022, 11, 29, 12, 30, 0, 0, tzinfo=UTC)
    for rating, ivl in zip(_OFFICIAL_MEMO_RATINGS, _OFFICIAL_MEMO_IVLS, strict=True):
        review_datetime = review_datetime + timedelta(days=ivl)
        card, _ = review_card(
            scheduler, card, rating, review_datetime=review_datetime
        )
    assert card.stability == pytest.approx(53.62691, abs=1e-4)
    assert card.difficulty == pytest.approx(6.3574867, abs=1e-4)


def test_attachment_grain_l4_and_explicit_l2_fallback() -> None:
    graph = load_sz_junior_math_graph()
    assert resolve_attachment_grain(graph, "ALG-QUAD-L4-formula") == "l4"
    # ZKS 引用型专题不展开 L4：仍是 l2_fallback 的合法样例。
    assert resolve_attachment_grain(graph, "ZKS-CAP") == "l2_fallback"
    with pytest.raises(FsrsServiceError, match="must attach to an L4"):
        resolve_attachment_grain(graph, "ALG-QUAD")


def test_fsrs_update_requires_committed_evidence() -> None:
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
        competency="recall",
        evidence_type="SpacedCorrect",
        confidence=0.9,
    )
    with pytest.raises(MasteryUpdateForbiddenError):
        apply_review_from_evidence(evidence=proposed, graph=graph)

    committed = pipe.commit(proposed.evidence_id)
    updated = apply_review_from_evidence(
        evidence=committed,
        graph=graph,
        review_datetime=datetime(2026, 8, 16, 12, 30, tzinfo=UTC),
    )
    assert updated.key.grain == "l4"
    assert updated.algorithm_fsrs == ALGORITHM_FSRS
    assert updated.last_rating == int(Rating.Easy)  # TP-15: SpacedCorrect → Easy
    assert updated.stability_days is not None
    assert updated.fsrs_due_at is not None


def test_time_on_task_cannot_drive_fsrs() -> None:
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
    with pytest.raises(FsrsServiceError, match="zero-weight|TimeOnTask"):
        apply_review_from_evidence(evidence=committed, graph=graph)


def test_initial_state_pins_algorithm_and_grain() -> None:
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        knowledge_point_id="ALG-QUAD-L4-disc",
        graph=graph,
    )
    assert state.key.grain == "l4"
    assert state.algorithm_fsrs == "fsrs:v6"
    fields = state.to_mastery_fsrs_fields()
    assert fields["grain"] == "l4"
    assert "mastery" not in fields
