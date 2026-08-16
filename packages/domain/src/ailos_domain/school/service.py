"""School Context service — exam_schedule / homework_item + planning occupancy.

Events: ExamScheduled / HomeworkCaptured (EVENT_MODEL).
Never writes Mastery. TeachingProgress changes must not emit MasteryUpdated.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import InMemoryEventStore
from ailos_domain.planning.school_priority import (
    SchoolPriorityDecision,
    evaluate_school_priority,
)
from ailos_domain.school.models import (
    ExamSchedule,
    HomeworkItem,
    HomeworkStatus,
    SchoolCalendar,
    SchoolRegistry,
    default_phase1_calendar,
    new_exam_id,
    new_homework_id,
)
from ailos_domain.school.sync import (
    ClassScheduleSyncPlaceholder,
    NullClassScheduleSync,
)
from ailos_domain.student import Student
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy

EVENT_EXAM_SCHEDULED = "ExamScheduled"
EVENT_HOMEWORK_CAPTURED = "HomeworkCaptured"

SCHOOL_EVENT_TYPES: frozenset[str] = frozenset(
    {EVENT_EXAM_SCHEDULED, EVENT_HOMEWORK_CAPTURED}
)


@dataclass
class SchoolService:
    """Deterministic school writes; feeds DeclaredSchoolOccupancy to Planning."""

    store: InMemoryEventStore
    registry: SchoolRegistry = field(default_factory=SchoolRegistry)
    producer_context: str = "school"
    class_schedule_sync: NullClassScheduleSync = field(
        default_factory=NullClassScheduleSync
    )

    def __post_init__(self) -> None:
        if self.registry.calendar is None:
            self.registry.calendar = default_phase1_calendar()

    @property
    def calendar(self) -> SchoolCalendar:
        cal = self.registry.calendar
        assert cal is not None
        return cal

    def schedule_exam(
        self,
        *,
        student: Student,
        exam_type: str,
        at: datetime,
        subjects: Sequence[str],
        weight: float,
        exam_id: UUID | None = None,
        occurred_at: datetime | None = None,
    ) -> ExamSchedule:
        now = occurred_at or datetime.now(UTC)
        eid = exam_id or new_exam_id()
        exam = ExamSchedule(
            exam_id=eid,
            student_id=student.student_id,
            exam_type=exam_type,
            at=at if at.tzinfo else at.replace(tzinfo=UTC),
            subjects=tuple(subjects),
            weight=float(weight),
        )
        self.registry.put_exam(exam)
        self.store.append(
            EventEnvelope.create(
                event_type=EVENT_EXAM_SCHEDULED,
                student_id=student.student_id,
                producer_context=self.producer_context,
                occurred_at=now,
                payload={
                    "exam_id": str(exam.exam_id),
                    "exam_type": exam.exam_type,
                    "at": exam.at.isoformat(),
                    "subjects": list(exam.subjects),
                    "weight": exam.weight,
                },
            )
        )
        return exam

    def capture_homework(
        self,
        *,
        student: Student,
        photo_refs: Sequence[str],
        due_at: datetime,
        subject: str,
        content_item_id: UUID | None = None,
        parsed: bool = False,
        source_ref: str | None = None,
        homework_id: UUID | None = None,
        occurred_at: datetime | None = None,
    ) -> HomeworkItem:
        refs = tuple(r.strip() for r in photo_refs if str(r).strip())
        if not refs:
            raise ValueError("photo_refs must be non-empty")
        now = occurred_at or datetime.now(UTC)
        hid = homework_id or new_homework_id()
        item = HomeworkItem(
            homework_id=hid,
            student_id=student.student_id,
            due_at=due_at if due_at.tzinfo else due_at.replace(tzinfo=UTC),
            subject=subject,
            photo_refs=refs,
            content_item_id=content_item_id,
            parsed=parsed,
            source_ref=source_ref or str(hid),
            status=HomeworkStatus.OPEN,
        )
        self.registry.put_homework(item)
        self.store.append(
            EventEnvelope.create(
                event_type=EVENT_HOMEWORK_CAPTURED,
                student_id=student.student_id,
                producer_context=self.producer_context,
                occurred_at=now,
                payload={
                    "homework_id": str(item.homework_id),
                    "photo_refs": list(item.photo_refs),
                    "due_at": item.due_at.isoformat(),
                    "subject": item.subject,
                    "content_item_id": (
                        str(item.content_item_id) if item.content_item_id else None
                    ),
                    "parsed": item.parsed,
                },
            )
        )
        return item

    def exam_occupancies(
        self, student_id: UUID
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        return self.registry.exam_occupancies(student_id)

    def homework_occupancies(
        self, student_id: UUID
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        return self.registry.homework_occupancies(student_id)

    def school_occupancies(
        self, student_id: UUID
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        return self.registry.school_occupancies(student_id)

    def evaluate_priority(
        self, student_id: UUID, *, now: datetime | None = None
    ) -> SchoolPriorityDecision:
        clock = now or datetime.now(UTC)
        return evaluate_school_priority(
            self.school_occupancies(student_id), now=clock
        )

    def class_schedule_placeholder(self) -> ClassScheduleSyncPlaceholder:
        return self.class_schedule_sync.placeholder()

    def context_query(
        self,
        *,
        student: Student,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        sid = student.student_id
        exams = self.registry.exams_for(sid)
        homework = self.registry.homework_for(sid)
        priority = self.evaluate_priority(sid, now=now)
        return {
            "student_profile": student.to_profile_dict(),
            "school_calendar": self.calendar.to_dict(),
            "exam_schedules": [e.to_dict() for e in exams],
            "homework_items": [h.to_dict() for h in homework],
            "homework_queue": [h.to_queue_entry() for h in homework],
            "planning_priority": priority.to_dict(),
            "class_schedule_sync": self.class_schedule_placeholder().to_dict(),
        }
