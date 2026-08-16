"""Business rules — CONSTRAINT_MODEL §6 as testable assertions.

Waste.LowValue is an interface mark only (Waste engine is a later TP).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from ailos_domain.constraint.models import ConstraintInstance, ConstraintType
from ailos_domain.time.schedule import ScheduleItemKind


class ElevateOption(StrEnum):
    """Allowed Elevate options when Time is Drum (§6.3)."""

    ADD_TIME = "add_time"
    SHRINK_GOAL = "shrink_goal"
    REDUCE_BUFFER = "reduce_buffer"  # must record risk


TIME_DRUM_ELEVATE_OPTIONS: frozenset[ElevateOption] = frozenset(
    {
        ElevateOption.ADD_TIME,
        ElevateOption.SHRINK_GOAL,
        ElevateOption.REDUCE_BUFFER,
    }
)


class ConstraintRuleError(ValueError):
    """Business-rule violation around Drum handling."""


@dataclass(frozen=True, slots=True)
class BufferReduceRiskNote:
    """Required risk record when Elevate chooses reduce_buffer (§6.3)."""

    reason: str
    recorded_at: datetime
    algorithm_note: str = "reduce_buffer_increases_schedule_risk"

    def to_dict(self) -> dict[str, Any]:
        return {
            "reason": self.reason,
            "recorded_at": self.recorded_at.isoformat().replace("+00:00", "Z"),
            "algorithm_note": self.algorithm_note,
        }


@dataclass(frozen=True, slots=True)
class WasteLowValueMark:
    """Interface-only Waste.LowValue structure (CONSTRAINT_MODEL §6.1).

    Full Waste Detection Engine is a later TP; Constraint Engine only emits the mark shape.
    """

    type: str  # always "LowValue"
    severity: str
    student_id: UUID
    drum_constraint_id: str
    node_id: str | None
    created_at: datetime
    algorithm_version: str = "waste-mark:v0-interface"
    event_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "severity": self.severity,
            "student_id": str(self.student_id),
            "drum_constraint_id": self.drum_constraint_id,
            "node_id": self.node_id,
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
            "algorithm_version": self.algorithm_version,
            "event_ids": list(self.event_ids),
        }


def forgetting_drum_forbids_chain_new(drum: ConstraintInstance | None) -> bool:
    """§6.2: Forgetting Drum → forbid scheduling ChainLearn / New on the chain."""
    return drum is not None and drum.type == ConstraintType.FORGETTING


def assert_forgetting_drum_blocks_chain_new(
    drum: ConstraintInstance | None,
    *,
    item_kind: ScheduleItemKind | str,
) -> None:
    """Testable assertion wiring Recall-first (TP-13) with Forgetting Drum."""
    kind = item_kind.value if isinstance(item_kind, ScheduleItemKind) else str(item_kind)
    if forgetting_drum_forbids_chain_new(drum) and kind == ScheduleItemKind.CHAIN_LEARN.value:
        raise ConstraintRuleError(
            "Forgetting Constraint is Drum — ChainLearn/New on critical chain forbidden"
        )


def elevate_options_for_time_drum(drum: ConstraintInstance | None) -> frozenset[ElevateOption]:
    """§6.3: Time Drum Elevate options are closed: add time / shrink goal / reduce buffer."""
    if drum is None or drum.type != ConstraintType.TIME:
        return frozenset()
    return TIME_DRUM_ELEVATE_OPTIONS


def assert_time_elevate_option_allowed(
    drum: ConstraintInstance | None,
    option: ElevateOption,
    *,
    buffer_risk_note: BufferReduceRiskNote | None = None,
) -> None:
    allowed = elevate_options_for_time_drum(drum)
    if option not in allowed:
        raise ConstraintRuleError(
            f"Elevate option {option.value!r} not allowed when Time is not Drum "
            f"(or unknown option); allowed={sorted(o.value for o in allowed)}"
        )
    if option == ElevateOption.REDUCE_BUFFER and buffer_risk_note is None:
        raise ConstraintRuleError("reduce_buffer Elevate requires BufferReduceRiskNote")


def exam_constraint_may_create_knowledge_points() -> bool:
    """§6.5: Exam only changes weights — never invents KPs."""
    return False


def assert_exam_does_not_invent_knowledge_points(
    exam_instance: ConstraintInstance,
    *,
    known_kp_ids: set[str] | frozenset[str],
) -> None:
    if exam_instance.type != ConstraintType.EXAM:
        raise ConstraintRuleError("expected Exam constraint")
    if exam_constraint_may_create_knowledge_points():
        raise ConstraintRuleError("invariant broken: Exam must not create KPs")
    if exam_instance.target_ref in known_kp_ids:
        raise ConstraintRuleError(
            f"Exam target_ref {exam_instance.target_ref!r} collides with a knowledge point id"
        )


def attention_drum_allows_rest(drum: ConstraintInstance | None) -> bool:
    """§6.4: Attention Drum → Next Action may be rest (rest is not failure)."""
    return drum is not None and drum.type == ConstraintType.ATTENTION


def mark_waste_low_value(
    *,
    student_id: UUID,
    drum: ConstraintInstance,
    node_id: str | None,
    created_at: datetime,
    severity: str = "medium",
) -> WasteLowValueMark:
    """§6.1 interface: non-Drum polish that steals Drum time → Waste.LowValue mark."""
    return WasteLowValueMark(
        type="LowValue",
        severity=severity,
        student_id=student_id,
        drum_constraint_id=drum.constraint_id,
        node_id=node_id,
        created_at=created_at,
    )
