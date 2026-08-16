"""TP-29: Homework due/imminent suppresses system New (SCHOOL_CONTEXT §6)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from ailos_domain.events import InMemoryEventStore
from ailos_domain.fixtures import load_student_a
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    allocate_buffers,
    allows_system_new_lesson,
    build_critical_chain,
    build_plan_items,
    evaluate_school_priority,
    unmastered_display_mastery_for_quad_path,
)
from ailos_domain.planning.next_action import project_next_action_decision
from ailos_domain.school import HomeworkStatus, SchoolService
from ailos_domain.time.occupancy import OccupancySource
from ailos_domain.time.schedule import ScheduleItemKind


def test_homework_due_beats_system_new_lessons() -> None:
    """SCHOOL_CONTEXT §6: 作业到期与系统任务冲突 → 作业胜."""
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    student = load_student_a()
    svc = SchoolService(store=InMemoryEventStore())
    item = svc.capture_homework(
        student=student,
        photo_refs=("img-hw-due",),
        due_at=now - timedelta(hours=1),  # already due
        subject="Mathematics",
        occurred_at=now,
    )
    assert item.status == HomeworkStatus.OPEN
    occ = item.to_occupancy()
    assert occ.source == OccupancySource.HOMEWORK
    assert occ.end == item.due_at

    occupancies = svc.school_occupancies(student.student_id)
    decision = evaluate_school_priority(occupancies, now=now)
    assert decision.homework_due_or_imminent
    assert not decision.exam_within_48h
    assert decision.suppress_unrelated_new_lessons
    assert decision.nearest_homework is not None
    assert decision.nearest_homework.occupancy_id == occ.occupancy_id
    assert decision.priority_rank_note.startswith("1.exam_48h 2.homework")
    assert not allows_system_new_lesson(
        decision, knowledge_point_id="FUN-QUAD", exam_related_kp_ids=frozenset()
    )

    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(weekly_available_minutes=600, now=now)
    items = build_plan_items(
        chain,
        buffers,
        due_cards=(),
        school=decision,
        exam_related_kp_ids=frozenset(),
    )
    assert any(
        i.item_id.startswith("homework:") and i.label == "校内作业（优先）"
        for i in items
    )
    assert not any(i.kind == ScheduleItemKind.CHAIN_LEARN for i in items)

    next_action = project_next_action_decision(
        items, buffers=buffers, suppress_new_on_red=False
    )
    assert next_action is not None
    assert next_action["type"] == "Homework"
    assert "作业" in next_action["title"]
    assert next_action["plan_item_id"] == occ.occupancy_id


def test_homework_imminent_within_24h_also_suppresses() -> None:
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    student = load_student_a()
    svc = SchoolService(store=InMemoryEventStore())
    svc.capture_homework(
        student=student,
        photo_refs=("img-hw-soon",),
        due_at=now + timedelta(hours=12),
        subject="Mathematics",
        occurred_at=now,
    )
    decision = evaluate_school_priority(
        svc.school_occupancies(student.student_id), now=now
    )
    assert decision.homework_due_or_imminent
    assert decision.suppress_unrelated_new_lessons


def test_homework_far_future_does_not_suppress() -> None:
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    student = load_student_a()
    svc = SchoolService(store=InMemoryEventStore())
    svc.capture_homework(
        student=student,
        photo_refs=("img-hw-later",),
        due_at=now + timedelta(days=3),
        subject="Mathematics",
        occurred_at=now,
    )
    decision = evaluate_school_priority(
        svc.school_occupancies(student.student_id), now=now
    )
    assert not decision.homework_due_or_imminent
    assert not decision.suppress_unrelated_new_lessons


def test_done_homework_excluded_from_occupancy() -> None:
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    student = load_student_a()
    svc = SchoolService(store=InMemoryEventStore())
    item = svc.capture_homework(
        student=student,
        photo_refs=("img-hw-done",),
        due_at=now,
        subject="Mathematics",
        occurred_at=now,
    )
    svc.registry.put_homework(replace(item, status=HomeworkStatus.DONE))
    assert svc.homework_occupancies(student.student_id) == ()
    decision = evaluate_school_priority(
        svc.school_occupancies(student.student_id), now=now
    )
    assert not decision.homework_due_or_imminent
