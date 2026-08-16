"""Buffer allocation — BUFFER_MODEL §1/§4/§5; after chain, before scheduling.

CCPM: concentrate safety time in Buffer; forbid per-task ×1.5 padding.
Buffers are not free practice time.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta

from ailos_domain.planning.models import (
    DEFAULT_BUFFER_BUDGET,
    BufferAllocation,
    BufferColor,
    BufferKind,
    PlanBuffers,
)
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy, OccupancySource

# BUFFER_MODEL §4 MVP ratios
REVIEW_RATIO = 0.20
SCHEDULE_RATIO = 0.15
FORGETTING_PADDING = 0.10
EXAM_HORIZON_DAYS = 21
EXAM_DAILY_MINUTES = 30


def consumption_ratio(
    planned_mastery: float,
    actual_mastery: float,
    *,
    buffer_budget: float = DEFAULT_BUFFER_BUDGET,
) -> float:
    """BUFFER_MODEL §2: Consumption = Planned − Actual; ratio vs budget."""
    consumption = planned_mastery - actual_mastery
    if buffer_budget <= 0:
        return 1.0 if consumption > 0 else 0.0
    return max(0.0, min(1.0, consumption / buffer_budget))


def color_from_ratio(ratio: float) -> BufferColor:
    """BUFFER_MODEL §3 green / yellow / red."""
    if ratio > 2.0 / 3.0:
        return BufferColor.RED
    if ratio >= 1.0 / 3.0:
        return BufferColor.YELLOW
    return BufferColor.GREEN


def allocate_buffers(
    *,
    weekly_available_minutes: int,
    forgetting_due_minutes: int = 0,
    exam_occupancies: Sequence[DeclaredSchoolOccupancy] = (),
    now: datetime | None = None,
    planned_mastery: Mapping[str, float] | None = None,
    actual_mastery: Mapping[str, float] | None = None,
    buffer_budget: float = DEFAULT_BUFFER_BUDGET,
) -> PlanBuffers:
    """Allocate four buffers after chain is fixed (CCPM §4 / BUFFER §4).

    Does **not** inflate each chain task by 1.5×.
    """
    if weekly_available_minutes < 0:
        raise ValueError("weekly_available_minutes must be >= 0")

    planned = planned_mastery or {}
    actual = actual_mastery or {}

    def _mastery_pair(key: str) -> tuple[float | None, float | None, float, BufferColor]:
        if key not in planned and key not in actual:
            return None, None, 0.0, BufferColor.GREEN
        p = float(planned.get(key, 0.0))
        a = float(actual.get(key, 0.0))
        ratio = consumption_ratio(p, a, buffer_budget=buffer_budget)
        return p, a, ratio, color_from_ratio(ratio)

    review_mins = max(0, int(round(weekly_available_minutes * REVIEW_RATIO)))
    schedule_mins = max(0, int(round(weekly_available_minutes * SCHEDULE_RATIO)))
    forgetting_mins = max(
        0, int(round(forgetting_due_minutes * (1.0 + FORGETTING_PADDING)))
    )

    exam_mins = 0
    if now is not None:
        horizon = now + timedelta(days=EXAM_HORIZON_DAYS)
        exams = [
            o
            for o in exam_occupancies
            if o.source == OccupancySource.EXAM_SCHEDULE and now <= o.start <= horizon
        ]
        if exams:
            # Daily summary block until nearest exam (BUFFER §4 Exam).
            nearest = min(exams, key=lambda o: o.start)
            days = max(1, (nearest.start.date() - now.date()).days)
            exam_mins = days * EXAM_DAILY_MINUTES

    rp, ra, rr, rc = _mastery_pair("review")
    fp, fa, fr, fc = _mastery_pair("forgetting")
    sp, sa, sr, sc = _mastery_pair("schedule")
    ep, ea, er, ec = _mastery_pair("exam")

    return PlanBuffers(
        review=BufferAllocation(
            kind=BufferKind.REVIEW,
            allocated_minutes=max(review_mins, 1) if weekly_available_minutes > 0 else 0,
            color=rc,
            consumption_ratio=rr,
            planned_mastery=rp,
            actual_mastery=ra,
            label="Review Buffer — Recall capacity (not free practice)",
        ),
        forgetting=BufferAllocation(
            kind=BufferKind.FORGETTING,
            allocated_minutes=max(forgetting_mins, 0),
            color=fc,
            consumption_ratio=fr,
            planned_mastery=fp,
            actual_mastery=fa,
            label="Forgetting Buffer — due FSRS protection",
        ),
        schedule=BufferAllocation(
            kind=BufferKind.SCHEDULE,
            allocated_minutes=max(schedule_mins, 1) if weekly_available_minutes > 0 else 0,
            color=sc,
            consumption_ratio=sr,
            planned_mastery=sp,
            actual_mastery=sa,
            label="Schedule Buffer — time-shock absorption",
        ),
        exam=BufferAllocation(
            kind=BufferKind.EXAM,
            allocated_minutes=exam_mins,
            color=ec,
            consumption_ratio=er,
            planned_mastery=ep,
            actual_mastery=ea,
            label="Exam Buffer — no new-chain-only before exam",
        ),
    )


def requires_replanning(buffers: PlanBuffers) -> bool:
    """BUFFER §5: any red triggers adaptive replanning."""
    return buffers.any_red()
