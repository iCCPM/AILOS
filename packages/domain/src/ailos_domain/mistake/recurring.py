"""Recurring escalation — MISTAKE_ENGINE §7.

Same (student, L4, root_family) Resolved then fails again within 14 days
→ Recurring → force conceptual diagnostic into plan (even if surface was Calculation).

Consecutive Recurring ≥ 2 → Waste.RepeatError; forbid homogeneous drill.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from ailos_domain.mistake.models import Mistake, MistakeState
from ailos_domain.mistake.taxonomy import RootFamily
from ailos_domain.planning.models import BufferKind, PlanItem
from ailos_domain.time.schedule import ScheduleItemKind

RECURRING_WINDOW_DAYS = 14
REPEAT_ERROR_THRESHOLD = 2


@dataclass(frozen=True, slots=True)
class WasteRepeatErrorMark:
    """Interface mark Waste.RepeatError (full Waste engine is later TP)."""

    type: str  # always "RepeatError"
    severity: str
    student_id: UUID
    knowledge_point_id: str
    root_family: str
    recurring_count: int
    mistake_id: UUID
    created_at: datetime
    algorithm_version: str = "waste-repeat-error:v1"
    requires_concept_or_l4_prereq: bool = True
    forbid_homogeneous_drill: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "severity": self.severity,
            "student_id": str(self.student_id),
            "knowledge_point_id": self.knowledge_point_id,
            "root_family": self.root_family,
            "recurring_count": self.recurring_count,
            "mistake_id": str(self.mistake_id),
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
            "algorithm_version": self.algorithm_version,
            "requires_concept_or_l4_prereq": self.requires_concept_or_l4_prereq,
            "forbid_homogeneous_drill": self.forbid_homogeneous_drill,
        }


@dataclass(frozen=True, slots=True)
class RecurringDecision:
    """Whether a post-Resolved failure escalates to Recurring."""

    escalate: bool
    within_window: bool
    window_days: int
    prior_resolved_at: datetime | None
    recurring_count_after: int
    force_conceptual_diagnosis: bool
    waste_repeat_error: WasteRepeatErrorMark | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "escalate": self.escalate,
            "within_window": self.within_window,
            "window_days": self.window_days,
            "prior_resolved_at": (
                self.prior_resolved_at.isoformat() if self.prior_resolved_at else None
            ),
            "recurring_count_after": self.recurring_count_after,
            "force_conceptual_diagnosis": self.force_conceptual_diagnosis,
            "waste_repeat_error": (
                self.waste_repeat_error.to_dict() if self.waste_repeat_error else None
            ),
        }


def evaluate_recurring_escalation(
    mistake: Mistake,
    *,
    failed_at: datetime,
    window_days: int = RECURRING_WINDOW_DAYS,
) -> RecurringDecision:
    """§7: Resolved → fail again in window → Recurring (+ Waste if count≥2)."""
    if mistake.state is not MistakeState.RESOLVED:
        return RecurringDecision(
            escalate=False,
            within_window=False,
            window_days=window_days,
            prior_resolved_at=mistake.resolved_at,
            recurring_count_after=mistake.recurring_count,
            force_conceptual_diagnosis=False,
            waste_repeat_error=None,
        )
    if mistake.resolved_at is None or mistake.primary_l4_id is None:
        return RecurringDecision(
            escalate=False,
            within_window=False,
            window_days=window_days,
            prior_resolved_at=mistake.resolved_at,
            recurring_count_after=mistake.recurring_count,
            force_conceptual_diagnosis=False,
            waste_repeat_error=None,
        )
    delta = failed_at - mistake.resolved_at
    within = timedelta(0) <= delta <= timedelta(days=window_days)
    if not within:
        return RecurringDecision(
            escalate=False,
            within_window=False,
            window_days=window_days,
            prior_resolved_at=mistake.resolved_at,
            recurring_count_after=mistake.recurring_count,
            force_conceptual_diagnosis=False,
            waste_repeat_error=None,
        )
    count_after = mistake.recurring_count + 1
    waste: WasteRepeatErrorMark | None = None
    if count_after >= REPEAT_ERROR_THRESHOLD:
        waste = WasteRepeatErrorMark(
            type="RepeatError",
            severity="high",
            student_id=mistake.student_id,
            knowledge_point_id=mistake.primary_l4_id,
            root_family=(
                mistake.root_family.value
                if mistake.root_family
                else RootFamily.CONCEPTUAL.value
            ),
            recurring_count=count_after,
            mistake_id=mistake.mistake_id,
            created_at=failed_at,
        )
    return RecurringDecision(
        escalate=True,
        within_window=True,
        window_days=window_days,
        prior_resolved_at=mistake.resolved_at,
        recurring_count_after=count_after,
        force_conceptual_diagnosis=True,
        waste_repeat_error=waste,
    )


def conceptual_diagnosis_plan_items(
    *,
    knowledge_point_id: str,
    mistake_id: UUID,
    duration_minutes: int = 30,
) -> tuple[PlanItem, ...]:
    """§7 / §8: force concept diagnosis into plan via TP-13 PlanItem shapes.

    Does not modify TP-13 assemblers — callers merge these items. Always includes
    ChainLearn (concept) + Reassess so tests can assert either kind exists.
    """
    return (
        PlanItem(
            item_id=f"mistake-concept:{mistake_id}:chain",
            kind=ScheduleItemKind.CHAIN_LEARN,
            duration_minutes=duration_minutes,
            knowledge_point_ids=(knowledge_point_id,),
            label="Recurring conceptual diagnosis (ChainLearn)",
        ),
        PlanItem(
            item_id=f"mistake-concept:{mistake_id}:reassess",
            kind=ScheduleItemKind.REASSESS,
            duration_minutes=min(45, duration_minutes),
            knowledge_point_ids=(knowledge_point_id,),
            buffer_kind=BufferKind.REVIEW,
            label="Recurring conceptual diagnosis (Reassess)",
        ),
    )


def plan_has_conceptual_diagnosis(items: Sequence[PlanItem]) -> bool:
    """§8 test helper: Recurring plan must contain ChainLearn or Reassess."""
    return any(
        i.kind in (ScheduleItemKind.CHAIN_LEARN, ScheduleItemKind.REASSESS)
        for i in items
    )
