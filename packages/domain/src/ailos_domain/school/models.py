"""School Context entities — SCHOOL_CONTEXT §2 / DATABASE_SCHEMA §10.

Field names match packages/contracts schema (exam_schedule / homework_item).
TeachingProgress / ClassSchedule sync remain architecture placeholders.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.time.occupancy import DeclaredSchoolOccupancy, OccupancySource

# Default exam duration when mapping ExamSchedule.at → occupancy window.
DEFAULT_EXAM_DURATION = timedelta(hours=2)
# Homework occupancy: a short block ending at due_at (deadline = end).
DEFAULT_HOMEWORK_SLOT = timedelta(hours=1)


class HomeworkStatus(StrEnum):
    OPEN = "open"
    DONE = "done"
    OVERDUE = "overdue"


@dataclass(frozen=True, slots=True)
class SchoolCalendarDay:
    date: str
    kind: str
    label: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"date": self.date, "kind": self.kind, "label": self.label}


@dataclass(frozen=True, slots=True)
class SchoolCalendar:
    year: int
    region: str
    days: tuple[SchoolCalendarDay, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "year": self.year,
            "region": self.region,
            "days": [d.to_dict() for d in self.days],
        }


@dataclass(frozen=True, slots=True)
class ExamSchedule:
    """SCHOOL_CONTEXT ExamSchedule — school is primary system."""

    exam_id: UUID
    student_id: UUID
    exam_type: str
    at: datetime
    subjects: tuple[str, ...]
    weight: float

    def __post_init__(self) -> None:
        if not self.exam_type.strip():
            raise ValueError("exam_type must be non-empty")
        if self.at.tzinfo is None:
            raise ValueError("exam at must be timezone-aware")
        if not self.subjects:
            raise ValueError("subjects must be non-empty")
        if not (0.0 <= float(self.weight) <= 1.0):
            raise ValueError("weight must be in [0, 1]")

    def to_occupancy(
        self, *, duration: timedelta = DEFAULT_EXAM_DURATION
    ) -> DeclaredSchoolOccupancy:
        """Map to TP-12 DeclaredSchoolOccupancy (source=EXAM_SCHEDULE)."""
        return DeclaredSchoolOccupancy(
            occupancy_id=f"exam:{self.exam_id}",
            start=self.at,
            end=self.at + duration,
            source=OccupancySource.EXAM_SCHEDULE,
            label=f"{self.exam_type} ({','.join(self.subjects)})",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.exam_id),
            "student_id": str(self.student_id),
            "exam_type": self.exam_type,
            "at": self.at.isoformat().replace("+00:00", "Z"),
            "subjects": list(self.subjects),
            "weight": self.weight,
        }


@dataclass(frozen=True, slots=True)
class HomeworkItem:
    """SCHOOL_CONTEXT HomeworkItem + HomeworkQueue join fields."""

    homework_id: UUID
    student_id: UUID
    due_at: datetime
    subject: str
    photo_refs: tuple[str, ...] = ()
    content_item_id: UUID | None = None
    parsed: bool = False
    source_ref: str | None = None
    status: HomeworkStatus = HomeworkStatus.OPEN

    def __post_init__(self) -> None:
        if self.due_at.tzinfo is None:
            raise ValueError("due_at must be timezone-aware")
        if not self.subject.strip():
            raise ValueError("subject must be non-empty")

    def to_queue_entry(self) -> dict[str, Any]:
        return {
            "due_at": self.due_at.isoformat().replace("+00:00", "Z"),
            "subject": self.subject,
            "source_ref": self.source_ref or str(self.homework_id),
            "status": self.status.value,
        }

    def to_occupancy(
        self, *, duration: timedelta = DEFAULT_HOMEWORK_SLOT
    ) -> DeclaredSchoolOccupancy:
        """Map to TP-12 DeclaredSchoolOccupancy (source=HOMEWORK); end == due_at."""
        start = self.due_at - duration
        if start >= self.due_at:
            start = self.due_at - timedelta(minutes=1)
        return DeclaredSchoolOccupancy(
            occupancy_id=f"homework:{self.homework_id}",
            start=start,
            end=self.due_at,
            source=OccupancySource.HOMEWORK,
            label=f"作业 {self.subject}",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.homework_id),
            "student_id": str(self.student_id),
            "content_item_id": (
                str(self.content_item_id) if self.content_item_id else None
            ),
            "photo_refs": list(self.photo_refs),
            "parsed": self.parsed,
            "due_at": self.due_at.isoformat().replace("+00:00", "Z"),
            "subject": self.subject,
            "source_ref": self.source_ref,
            "status": self.status.value,
        }


@dataclass
class SchoolRegistry:
    """In-memory Phase 1 school store (calendar / exams / homework)."""

    calendar: SchoolCalendar | None = None
    exams: dict[UUID, ExamSchedule] = field(default_factory=dict)
    homework: dict[UUID, HomeworkItem] = field(default_factory=dict)

    def put_exam(self, exam: ExamSchedule) -> ExamSchedule:
        self.exams[exam.exam_id] = exam
        return exam

    def put_homework(self, item: HomeworkItem) -> HomeworkItem:
        self.homework[item.homework_id] = item
        return item

    def exams_for(self, student_id: UUID) -> tuple[ExamSchedule, ...]:
        return tuple(
            sorted(
                (e for e in self.exams.values() if e.student_id == student_id),
                key=lambda e: e.at,
            )
        )

    def homework_for(self, student_id: UUID) -> tuple[HomeworkItem, ...]:
        return tuple(
            sorted(
                (h for h in self.homework.values() if h.student_id == student_id),
                key=lambda h: h.due_at,
            )
        )

    def exam_occupancies(
        self, student_id: UUID
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        return tuple(e.to_occupancy() for e in self.exams_for(student_id))

    def homework_occupancies(
        self, student_id: UUID
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        """Open/overdue homework only (DONE excluded) → HOMEWORK occupancy."""
        return tuple(
            h.to_occupancy()
            for h in self.homework_for(student_id)
            if h.status != HomeworkStatus.DONE
        )

    def school_occupancies(
        self, student_id: UUID
    ) -> tuple[DeclaredSchoolOccupancy, ...]:
        """Exam + homework occupancies for Planning school_priority (single feed)."""
        return self.exam_occupancies(student_id) + self.homework_occupancies(
            student_id
        )


def new_exam_id() -> UUID:
    return uuid4()


def new_homework_id() -> UUID:
    return uuid4()


def utc_now() -> datetime:
    return datetime.now(UTC)


def default_phase1_calendar(*, year: int = 2026) -> SchoolCalendar:
    """Minimal hand-entered calendar for Phase 1 (one student / sz region)."""
    return SchoolCalendar(
        year=year,
        region="shenzhen",
        days=(
            SchoolCalendarDay(date=f"{year}-02-10", kind="holiday", label="寒假"),
            SchoolCalendarDay(date=f"{year}-08-16", kind="exam_week", label="模拟考周"),
        ),
    )
