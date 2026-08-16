"""TP-13: Recall-first (T-P7) + school exam 48h priority (T-SCH1 / SCHOOL §6)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from ailos_domain.forgetting.models import (
    ALGORITHM_FSRS,
    DEFAULT_FSRS_COMPETENCY,
    FsrsCardKey,
    FsrsMemoryState,
)
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    DueRecallCard,
    allocate_buffers,
    allows_system_new_lesson,
    build_critical_chain,
    build_plan_items,
    evaluate_school_priority,
    exam_within_48h_occupancy,
    list_due_cards,
    recall_suppresses_new_lessons,
    unmastered_display_mastery_for_quad_path,
)
from ailos_domain.time.schedule import ScheduleItemKind


def _due_state(kp: str, *, due: datetime, r: float = 0.4) -> FsrsMemoryState:
    return FsrsMemoryState(
        key=FsrsCardKey(
            student_id=uuid4(),
            knowledge_point_id=kp,
            competency=DEFAULT_FSRS_COMPETENCY,
            grain="l4",
        ),
        stability_days=2.0,
        difficulty=5.0,
        retrievability=r,
        fsrs_due_at=due,
        last_rating=3,
        last_review_at=due - timedelta(days=2),
        algorithm_fsrs=ALGORITHM_FSRS,
        card_payload={},
    )


def test_due_fsrs_suppresses_chain_learn() -> None:
    """T-P7: non-empty due queue → no ChainLearn (new lesson) in plan items."""
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    due = list_due_cards(
        (_due_state("ALG-QUAD-L4-formula", due=now - timedelta(hours=1)),),
        now=now,
    )
    assert recall_suppresses_new_lessons(due)

    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(weekly_available_minutes=600, forgetting_due_minutes=15)
    items = build_plan_items(chain, buffers, due_cards=due)
    assert any(i.kind == ScheduleItemKind.RECALL for i in items)
    assert not any(i.kind == ScheduleItemKind.CHAIN_LEARN for i in items)


def test_exam_48h_blocks_unrelated_new_lessons() -> None:
    """SCHOOL_CONTEXT §6: within 48h, Next Action must not prioritize unrelated new lessons."""
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    exam = exam_within_48h_occupancy(now=now, hours_until_exam=24)
    decision = evaluate_school_priority((exam,), now=now)
    assert decision.exam_within_48h
    assert decision.suppress_unrelated_new_lessons
    assert not allows_system_new_lesson(
        decision, knowledge_point_id="FUN-QUAD", exam_related_kp_ids=frozenset()
    )
    assert allows_system_new_lesson(
        decision,
        knowledge_point_id="FUN-QUAD",
        exam_related_kp_ids=frozenset({"FUN-QUAD"}),
    )

    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(
        weekly_available_minutes=600, exam_occupancies=(exam,), now=now
    )
    items = build_plan_items(
        chain,
        buffers,
        school=decision,
        exam_related_kp_ids=frozenset(),
    )
    assert not any(i.kind == ScheduleItemKind.CHAIN_LEARN for i in items)
    assert any(
        i.kind in (ScheduleItemKind.REASSESS, ScheduleItemKind.BUFFER_PROTECT)
        for i in items
    )


def test_no_due_allows_chain_learn() -> None:
    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(weekly_available_minutes=600)
    items = build_plan_items(chain, buffers, due_cards=())
    assert any(i.kind == ScheduleItemKind.CHAIN_LEARN for i in items)
    assert isinstance(DueRecallCard, type)
