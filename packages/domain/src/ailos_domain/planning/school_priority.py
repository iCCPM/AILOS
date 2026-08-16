"""School priority — SCHOOL_CONTEXT §3/§6; uses TP-12 DeclaredSchoolOccupancy fixtures.

TP-23 will plug real ExamSchedule; interface stays DeclaredSchoolOccupancy.
Within 48h of an exam, Next Action must not prioritize unrelated system new lessons.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from ailos_domain.time.occupancy import DeclaredSchoolOccupancy, OccupancySource

EXAM_PRIORITY_HORIZON = timedelta(hours=48)


@dataclass(frozen=True, slots=True)
class SchoolPriorityDecision:
    """Planning priority gate for Next Action / plan item selection."""

    exam_within_48h: bool
    nearest_exam: DeclaredSchoolOccupancy | None
    suppress_unrelated_new_lessons: bool
    priority_rank_note: str

    def to_dict(self) -> dict[str, object]:
        return {
            "exam_within_48h": self.exam_within_48h,
            "nearest_exam_id": (
                self.nearest_exam.occupancy_id if self.nearest_exam else None
            ),
            "suppress_unrelated_new_lessons": self.suppress_unrelated_new_lessons,
            "priority_rank_note": self.priority_rank_note,
        }


def exams_within_horizon(
    occupancy: Sequence[DeclaredSchoolOccupancy],
    *,
    now: datetime,
    horizon: timedelta = EXAM_PRIORITY_HORIZON,
) -> tuple[DeclaredSchoolOccupancy, ...]:
    end = now + horizon
    found = [
        o
        for o in occupancy
        if o.source == OccupancySource.EXAM_SCHEDULE and now <= o.start <= end
    ]
    return tuple(sorted(found, key=lambda o: o.start))


def evaluate_school_priority(
    occupancy: Sequence[DeclaredSchoolOccupancy],
    *,
    now: datetime,
) -> SchoolPriorityDecision:
    """SCHOOL_CONTEXT §3: exam 48h > homework > forgetting red > Drum > chain.

    For TP-13: when exam ∈ 48h, suppress unrelated system ChainLearn (new lessons).
    """
    exams = exams_within_horizon(occupancy, now=now)
    nearest = exams[0] if exams else None
    within = nearest is not None
    return SchoolPriorityDecision(
        exam_within_48h=within,
        nearest_exam=nearest,
        suppress_unrelated_new_lessons=within,
        priority_rank_note=(
            "1.exam_48h 2.homework 3.forgetting_red 4.drum 5.chain"
            if within
            else "no_exam_48h"
        ),
    )


def allows_system_new_lesson(
    decision: SchoolPriorityDecision,
    *,
    knowledge_point_id: str,
    exam_related_kp_ids: frozenset[str] | set[str] = frozenset(),
) -> bool:
    """Unrelated system new lesson blocked inside exam 48h window."""
    if not decision.suppress_unrelated_new_lessons:
        return True
    return knowledge_point_id in exam_related_kp_ids
