"""TP-23: ExamSchedule entity → DeclaredSchoolOccupancy → school 48h priority."""

from __future__ import annotations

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
from ailos_domain.school import (
    ClassScheduleSyncNotImplemented,
    NullClassScheduleSync,
    SchoolService,
)
from ailos_domain.time.occupancy import OccupancySource
from ailos_domain.time.schedule import ScheduleItemKind


def test_exam_schedule_maps_to_occupancy_and_blocks_new_lessons() -> None:
    """AC: 考试 48h 内系统新课让路 — real ExamSchedule entity (not fixture-only)."""
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    student = load_student_a()
    svc = SchoolService(store=InMemoryEventStore())
    exam = svc.schedule_exam(
        student=student,
        exam_type="midterm",
        at=now + timedelta(hours=24),
        subjects=("Mathematics",),
        weight=0.8,
        occurred_at=now,
    )
    occ = exam.to_occupancy()
    assert occ.source == OccupancySource.EXAM_SCHEDULE
    assert occ.occupancy_id == f"exam:{exam.exam_id}"

    occupancies = svc.exam_occupancies(student.student_id)
    decision = evaluate_school_priority(occupancies, now=now)
    assert decision.exam_within_48h
    assert decision.suppress_unrelated_new_lessons
    assert decision.nearest_exam is not None
    assert decision.nearest_exam.occupancy_id == occ.occupancy_id
    assert not allows_system_new_lesson(
        decision, knowledge_point_id="FUN-QUAD", exam_related_kp_ids=frozenset()
    )

    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(
        weekly_available_minutes=600,
        exam_occupancies=occupancies,
        now=now,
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


def test_homework_capture_emits_event_and_queue_row() -> None:
    student = load_student_a()
    store = InMemoryEventStore()
    svc = SchoolService(store=store)
    due = datetime(2026, 8, 17, 18, 0, tzinfo=UTC)
    item = svc.capture_homework(
        student=student,
        photo_refs=("img-ref-001",),
        due_at=due,
        subject="Mathematics",
    )
    assert item.photo_refs == ("img-ref-001",)
    assert item.parsed is False
    q = svc.context_query(student=student)
    assert len(q["homework_items"]) == 1
    assert q["homework_queue"][0]["source_ref"] == str(item.homework_id)
    assert any(e.event_type == "HomeworkCaptured" for e in store.list_all())


def test_class_schedule_sync_is_architecture_placeholder() -> None:
    port = NullClassScheduleSync()
    ph = port.placeholder()
    assert ph.status == "architecture_placeholder"
    try:
        port.sync_from_official(student_id="x")
        raise AssertionError("expected ClassScheduleSyncNotImplemented")
    except ClassScheduleSyncNotImplemented:
        pass
