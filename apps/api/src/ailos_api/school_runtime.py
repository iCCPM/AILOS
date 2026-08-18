"""In-process School Context runtime ? exam_schedule / homework / calendar (TP-23)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from ailos_domain.events import EventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.school import SchoolService
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy

from ailos_api.event_store import get_event_store
from ailos_api.settings_runtime import get_settings_runtime

_AS_OF = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)


@dataclass
class SchoolRuntime:
    store: EventStore = field(default_factory=get_event_store)
    service: SchoolService = field(init=False)
    as_of: datetime = _AS_OF

    def __post_init__(self) -> None:
        self.service = SchoolService(store=self.store)
        from ailos_api.bootstrap import should_seed_runtime_demos

        if should_seed_runtime_demos():
            self._seed_demo()

    def _seed_demo(self) -> None:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        # Seed an exam outside 48h so default Today view stays unchanged unless
        # tests/commands schedule a nearer exam.
        self.service.schedule_exam(
            student=student,
            exam_type="monthly_quiz",
            at=self.as_of + timedelta(days=5),
            subjects=("Mathematics",),
            weight=0.5,
            occurred_at=self.as_of,
        )

    def school_context_query(
        self, student_id: UUID | None = None, *, now: datetime | None = None
    ) -> dict[str, Any]:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        sid = student_id or STUDENT_A_ID
        if sid != student.student_id:
            profile = {**student.to_profile_dict(), "student_id": str(sid)}
            # Phase 1: empty school rows for non-A students
            return {
                "student_profile": profile,
                "school_calendar": self.service.calendar.to_dict(),
                "exam_schedules": [],
                "homework_items": [],
                "homework_queue": [],
                "planning_priority": {
                    "exam_within_48h": False,
                    "nearest_exam_id": None,
                    "homework_due_or_imminent": False,
                    "nearest_homework_id": None,
                    "suppress_unrelated_new_lessons": False,
                    "priority_rank_note": "no_exam_48h_no_homework_due",
                },
                "class_schedule_sync": self.service.class_schedule_placeholder().to_dict(),
            }
        return self.service.context_query(student=student, now=now or self.as_of)

    def exam_occupancies(
        self, student_id: UUID | None = None
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        sid = student_id or STUDENT_A_ID
        return self.service.exam_occupancies(sid)

    def homework_occupancies(
        self, student_id: UUID | None = None
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        sid = student_id or STUDENT_A_ID
        return self.service.homework_occupancies(sid)

    def school_occupancies(
        self, student_id: UUID | None = None
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        sid = student_id or STUDENT_A_ID
        return self.service.school_occupancies(sid)

    def schedule_exam(
        self,
        *,
        student_id: UUID,
        exam_type: str,
        at: datetime,
        subjects: list[str],
        weight: float,
    ) -> dict[str, Any]:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        if student_id != student.student_id:
            raise ValueError("unknown student for Phase 1")
        exam = self.service.schedule_exam(
            student=student,
            exam_type=exam_type,
            at=at,
            subjects=subjects,
            weight=weight,
        )
        return {"exam_schedule": exam.to_dict()}

    def capture_homework(
        self,
        *,
        student_id: UUID,
        photo_refs: list[str],
        due_at: datetime,
        subject: str,
        content_item_id: UUID | None = None,
        parsed: bool = False,
        source_ref: str | None = None,
    ) -> dict[str, Any]:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        if student_id != student.student_id:
            raise ValueError("unknown student for Phase 1")
        item = self.service.capture_homework(
            student=student,
            photo_refs=photo_refs,
            due_at=due_at,
            subject=subject,
            content_item_id=content_item_id,
            parsed=parsed,
            source_ref=source_ref,
        )
        return {"homework_item": item.to_dict()}


_RUNTIME: SchoolRuntime | None = None


def get_school_runtime() -> SchoolRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = SchoolRuntime()
    return _RUNTIME


def reset_school_runtime() -> None:
    global _RUNTIME
    _RUNTIME = None
