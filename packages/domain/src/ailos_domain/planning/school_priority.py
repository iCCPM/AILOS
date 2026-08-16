"""School priority — SCHOOL_CONTEXT §3/§6 single kernel (TP-13/23/29/28).

Priority order (single口径; comments must match code):
  1. exam_48h  2. homework  3. forgetting_red  4. drum  5. chain

Occupancy interface stays DeclaredSchoolOccupancy:
  - EXAM_SCHEDULE from ExamSchedule.to_occupancy() (TP-23)
  - HOMEWORK from HomeworkItem.to_occupancy() (TP-29)

Windows come from PlanningPolicy (TP-28); defaults 48h / 24h.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from ailos_domain.planning.planning_policy import PlanningPolicy, get_planning_policy
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy, OccupancySource

PRIORITY_RANK_NOTE = "1.exam_48h 2.homework 3.forgetting_red 4.drum 5.chain"


@dataclass(frozen=True, slots=True)
class SchoolPriorityDecision:
    """Planning priority gate for Next Action / plan item selection."""

    exam_within_48h: bool
    nearest_exam: DeclaredSchoolOccupancy | None
    homework_due_or_imminent: bool
    nearest_homework: DeclaredSchoolOccupancy | None
    suppress_unrelated_new_lessons: bool
    priority_rank_note: str

    def to_dict(self) -> dict[str, object]:
        return {
            "exam_within_48h": self.exam_within_48h,
            "nearest_exam_id": (
                self.nearest_exam.occupancy_id if self.nearest_exam else None
            ),
            "homework_due_or_imminent": self.homework_due_or_imminent,
            "nearest_homework_id": (
                self.nearest_homework.occupancy_id if self.nearest_homework else None
            ),
            "suppress_unrelated_new_lessons": self.suppress_unrelated_new_lessons,
            "priority_rank_note": self.priority_rank_note,
        }


def exams_within_horizon(
    occupancy: Sequence[DeclaredSchoolOccupancy],
    *,
    now: datetime,
    horizon: timedelta | None = None,
    policy: PlanningPolicy | None = None,
) -> tuple[DeclaredSchoolOccupancy, ...]:
    pol = policy or get_planning_policy()
    window = horizon if horizon is not None else pol.exam_priority_horizon
    end = now + window
    found = [
        o
        for o in occupancy
        if o.source == OccupancySource.EXAM_SCHEDULE and now <= o.start <= end
    ]
    return tuple(sorted(found, key=lambda o: o.start))


def homework_due_or_imminent(
    occupancy: Sequence[DeclaredSchoolOccupancy],
    *,
    now: datetime,
    horizon: timedelta | None = None,
    policy: PlanningPolicy | None = None,
) -> tuple[DeclaredSchoolOccupancy, ...]:
    """Open homework whose deadline (occupancy.end == due_at) is due or within horizon.

    Includes overdue (end <= now) and imminent (now < end <= now+horizon).
    """
    pol = policy or get_planning_policy()
    window = horizon if horizon is not None else pol.homework_due_horizon
    limit = now + window
    found = [
        o
        for o in occupancy
        if o.source == OccupancySource.HOMEWORK and o.end <= limit
    ]
    return tuple(sorted(found, key=lambda o: o.end))


def evaluate_school_priority(
    occupancy: Sequence[DeclaredSchoolOccupancy],
    *,
    now: datetime,
    policy: PlanningPolicy | None = None,
) -> SchoolPriorityDecision:
    """SCHOOL_CONTEXT §3: exam window > homework > forgetting red > Drum > chain.

    Suppress unrelated system ChainLearn when exam ∈ configured exam window
    **or** homework is due/imminent (TP-13 exam + TP-29 homework + TP-28 config).
    """
    pol = policy or get_planning_policy()
    exams = exams_within_horizon(occupancy, now=now, policy=pol)
    nearest_exam = exams[0] if exams else None
    exam_within = nearest_exam is not None

    homework = homework_due_or_imminent(occupancy, now=now, policy=pol)
    nearest_hw = homework[0] if homework else None
    hw_due = nearest_hw is not None

    suppress = exam_within or hw_due
    if exam_within or hw_due:
        note = PRIORITY_RANK_NOTE
    else:
        note = "no_exam_48h_no_homework_due"

    return SchoolPriorityDecision(
        exam_within_48h=exam_within,
        nearest_exam=nearest_exam,
        homework_due_or_imminent=hw_due,
        nearest_homework=nearest_hw,
        suppress_unrelated_new_lessons=suppress,
        priority_rank_note=note,
    )


def allows_system_new_lesson(
    decision: SchoolPriorityDecision,
    *,
    knowledge_point_id: str,
    exam_related_kp_ids: frozenset[str] | set[str] = frozenset(),
) -> bool:
    """Unrelated system new lesson blocked when exam window or homework due/imminent."""
    if not decision.suppress_unrelated_new_lessons:
        return True
    # Exam-related KPs may still proceed under exam window; homework alone blocks all New.
    if decision.exam_within_48h:
        return knowledge_point_id in exam_related_kp_ids
    return False
