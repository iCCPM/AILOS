"""TP-13: Plan item ⊆ chain ∪ buffer + buffer allocation (T-CCPM1 / T-BUF1)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    BufferKind,
    PlanValidationError,
    allocate_buffers,
    assert_items_subset_of_chain_and_buffers,
    build_critical_chain,
    build_plan_items,
    color_from_ratio,
    consumption_ratio,
    requires_replanning,
    unmastered_display_mastery_for_quad_path,
    validate_plan_structure,
)
from ailos_domain.planning.models import PlanItem
from ailos_domain.time.schedule import ScheduleItemKind


def test_consumption_red_triggers_replanning() -> None:
    """T-BUF1: planned 0.8 − actual 0.5 / budget 0.15 → red → replan."""
    ratio = consumption_ratio(0.8, 0.5, buffer_budget=0.15)
    assert ratio == pytest.approx(1.0)
    assert color_from_ratio(ratio).value == "red"
    buffers = allocate_buffers(
        weekly_available_minutes=600,
        planned_mastery={"review": 0.8},
        actual_mastery={"review": 0.5},
    )
    assert buffers.review.color.value == "red"
    assert requires_replanning(buffers)


def test_buffer_not_per_task_padding() -> None:
    """Safety time concentrated in buffers — review≈20%, schedule≈15% of week."""
    buffers = allocate_buffers(weekly_available_minutes=1000, forgetting_due_minutes=100)
    assert buffers.review.allocated_minutes == 200
    assert buffers.schedule.allocated_minutes == 150
    assert buffers.forgetting.allocated_minutes == 110  # 100 * 1.1
    # No task-level ×1.5 API exists; buffers are independent blocks.


def test_items_subset_of_chain_and_buffer_actions() -> None:
    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(weekly_available_minutes=600)
    items = build_plan_items(chain, buffers, include_chain_learn=True)
    validate_plan_structure(chain=chain, items=items, buffers=buffers)
    assert_items_subset_of_chain_and_buffers(items, chain)
    assert all(
        i.kind != ScheduleItemKind.CHAIN_LEARN
        or set(i.knowledge_point_ids) <= set(chain.node_ids)
        for i in items
    )
    assert any(i.kind == ScheduleItemKind.BUFFER_PROTECT for i in items)


def test_off_chain_learn_rejected() -> None:
    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    rogue = PlanItem(
        item_id="rogue",
        kind=ScheduleItemKind.CHAIN_LEARN,
        duration_minutes=30,
        knowledge_point_ids=("GEO-CIRC",),  # not on FUN-QUAD critical chain typically
    )
    # GEO-CIRC is almost certainly not on the algebra→quad chain
    if "GEO-CIRC" in chain.node_ids:
        pytest.skip("unexpected chain membership")
    with pytest.raises(PlanValidationError, match="not on critical chain"):
        assert_items_subset_of_chain_and_buffers((rogue,), chain)


def test_misc_practice_not_constructible_as_plan_kind() -> None:
    with pytest.raises(ValueError):
        ScheduleItemKind("MiscPractice")


def test_exam_buffer_allocates_before_exam() -> None:
    from ailos_domain.planning.fixtures import exam_within_48h_occupancy

    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    exam = exam_within_48h_occupancy(now=now, hours_until_exam=24)
    buffers = allocate_buffers(
        weekly_available_minutes=600,
        exam_occupancies=(exam,),
        now=now,
    )
    assert buffers.exam.allocated_minutes > 0
    assert buffers.exam.kind == BufferKind.EXAM
