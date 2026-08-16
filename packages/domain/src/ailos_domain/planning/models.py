"""LearningPlan / CriticalChain / Buffer — CCPM §6 + BUFFER_MODEL §1.

Field names align with CCPM Learning Engine §6. Item kinds reuse ScheduleItemKind
(no MiscPractice).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.planning.errors import PlanningError
from ailos_domain.time.schedule import ALLOWED_SCHEDULE_KINDS, ScheduleItemKind
from ailos_domain.time.solver import SolverStatus


class PlanState(StrEnum):
    """STATE_MACHINES §7 Plan lifecycle."""

    SOLVING = "Solving"
    ACTIVE = "Active"
    ADAPTED = "Adapted"  # transitional label on the new version event path
    SUPERCEDED = "Superceded"  # old version after adapt
    FAILED = "Failed"


class BufferKind(StrEnum):
    """Four buffer types — BUFFER_MODEL §1."""

    REVIEW = "review"
    FORGETTING = "forgetting"
    SCHEDULE = "schedule"
    EXAM = "exam"


class BufferColor(StrEnum):
    """BUFFER_MODEL §3 derived colours."""

    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"


# Plan item kinds = CCPM §6 closed set (alias of ScheduleItemKind values).
PLAN_ITEM_KINDS: frozenset[str] = ALLOWED_SCHEDULE_KINDS

# Actions that protect buffers / retrieval / rest — not ChainLearn on the KP chain.
BUFFER_ACTION_KINDS: frozenset[str] = frozenset(
    {
        ScheduleItemKind.RECALL.value,
        ScheduleItemKind.REASSESS.value,
        ScheduleItemKind.BUFFER_PROTECT.value,
        ScheduleItemKind.REST.value,
    }
)

DEFAULT_MASTERY_THRESHOLD = 0.8
DEFAULT_BUFFER_BUDGET = 0.15  # OD-BUFFER-BUDGET


@dataclass(frozen=True, slots=True)
class CriticalLearningChain:
    """Ordered knowledge-point nodes — not a date table (CCPM §3)."""

    node_ids: tuple[str, ...]
    weights: tuple[float, ...]
    target_ids: frozenset[str]
    unresolved_ids: frozenset[str]
    drum_merged: bool = False

    def __post_init__(self) -> None:
        if len(self.node_ids) != len(self.weights):
            raise PlanningError("chain node_ids and weights length mismatch")
        object.__setattr__(self, "target_ids", frozenset(self.target_ids))
        object.__setattr__(self, "unresolved_ids", frozenset(self.unresolved_ids))

    def __bool__(self) -> bool:
        return bool(self.node_ids)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_ids": list(self.node_ids),
            "weights": list(self.weights),
            "target_ids": sorted(self.target_ids),
            "unresolved_ids": sorted(self.unresolved_ids),
            "drum_merged": self.drum_merged,
        }


@dataclass(frozen=True, slots=True)
class BufferAllocation:
    """One of four CCPM buffers — safety time concentrated here, not ×1.5 per task."""

    kind: BufferKind
    allocated_minutes: int
    color: BufferColor = BufferColor.GREEN
    consumption_ratio: float = 0.0
    planned_mastery: float | None = None
    actual_mastery: float | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        if self.allocated_minutes < 0:
            raise PlanningError("allocated_minutes must be >= 0")
        if not (0.0 <= self.consumption_ratio <= 1.0):
            raise PlanningError("consumption_ratio must be in [0, 1]")

    @property
    def is_red(self) -> bool:
        return self.color == BufferColor.RED

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "allocated_minutes": self.allocated_minutes,
            "color": self.color.value,
            "consumption_ratio": self.consumption_ratio,
            "planned_mastery": self.planned_mastery,
            "actual_mastery": self.actual_mastery,
            "label": self.label,
        }


@dataclass(frozen=True, slots=True)
class PlanBuffers:
    """buffers{ review, forgetting, schedule, exam } — CCPM §6."""

    review: BufferAllocation
    forgetting: BufferAllocation
    schedule: BufferAllocation
    exam: BufferAllocation

    def as_tuple(self) -> tuple[BufferAllocation, ...]:
        return (self.review, self.forgetting, self.schedule, self.exam)

    def any_red(self) -> bool:
        return any(b.is_red for b in self.as_tuple())

    def to_dict(self) -> dict[str, Any]:
        return {
            "review": self.review.to_dict(),
            "forgetting": self.forgetting.to_dict(),
            "schedule": self.schedule.to_dict(),
            "exam": self.exam.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class PlanItem:
    """Executable plan row — kind ∈ ChainLearn|Recall|Reassess|BufferProtect|Rest."""

    item_id: str
    kind: ScheduleItemKind
    duration_minutes: int
    knowledge_point_ids: tuple[str, ...] = ()
    predecessors: tuple[str, ...] = ()
    buffer_kind: BufferKind | None = None
    is_drum: bool = False
    suppresses_new_lesson: bool = False
    label: str | None = None

    def __post_init__(self) -> None:
        if self.kind.value not in PLAN_ITEM_KINDS:
            raise PlanningError(f"illegal plan item kind {self.kind!r}")
        if self.kind.value == "MiscPractice":
            raise PlanningError("MiscPractice is forbidden (CCPM §6)")
        if self.duration_minutes <= 0:
            raise PlanningError("duration_minutes must be positive")
        object.__setattr__(self, "knowledge_point_ids", tuple(self.knowledge_point_ids))
        object.__setattr__(self, "predecessors", tuple(self.predecessors))

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "kind": self.kind.value,
            "duration_minutes": self.duration_minutes,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "predecessors": list(self.predecessors),
            "buffer_kind": self.buffer_kind.value if self.buffer_kind else None,
            "is_drum": self.is_drum,
            "suppresses_new_lesson": self.suppresses_new_lesson,
            "label": self.label,
        }


@dataclass(frozen=True, slots=True)
class ElevateTimeRequest:
    """Explicit elevate-time ask when solver is infeasible — never silent drop buffers."""

    reason: str
    demand_minutes: int
    available_minutes: int
    solver_reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "reason": self.reason,
            "demand_minutes": self.demand_minutes,
            "available_minutes": self.available_minutes,
            "solver_reasons": list(self.solver_reasons),
        }


@dataclass(slots=True)
class LearningPlan:
    """CCPM §6 LearningPlan aggregate — versioned; Adapted → new Active, old Superceded."""

    plan_id: UUID
    goal_id: UUID
    student_id: UUID
    twin_version: str
    drum_id: str | None
    critical_chain: CriticalLearningChain
    buffers: PlanBuffers
    items: tuple[PlanItem, ...]
    solver_status: str
    version: int
    state: PlanState
    created_at: datetime
    updated_at: datetime
    last_event_id: UUID
    supersedes_plan_id: UUID | None = None
    elevate_time: ElevateTimeRequest | None = None
    assignment_payload: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.items = tuple(self.items)
        self.assignment_payload = dict(self.assignment_payload)
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise PlanningError("plan timestamps must be timezone-aware")
        if self.version < 1:
            raise PlanningError("plan version must be >= 1")

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": str(self.plan_id),
            "goal_id": str(self.goal_id),
            "student_id": str(self.student_id),
            "twin_version": self.twin_version,
            "drum_id": self.drum_id,
            "critical_chain": list(self.critical_chain.node_ids),
            "critical_chain_detail": self.critical_chain.to_dict(),
            "buffers": self.buffers.to_dict(),
            "items": [i.to_dict() for i in self.items],
            "solver_status": self.solver_status,
            "version": self.version,
            "state": self.state.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_event_id": str(self.last_event_id),
            "supersedes_plan_id": (
                str(self.supersedes_plan_id) if self.supersedes_plan_id else None
            ),
            "elevate_time": self.elevate_time.to_dict() if self.elevate_time else None,
            "assignment_payload": dict(self.assignment_payload),
        }

    def with_state(
        self,
        state: PlanState,
        *,
        last_event_id: UUID,
        updated_at: datetime,
        solver_status: str | None = None,
        elevate_time: ElevateTimeRequest | None = None,
        assignment_payload: Mapping[str, Any] | None = None,
    ) -> LearningPlan:
        return LearningPlan(
            plan_id=self.plan_id,
            goal_id=self.goal_id,
            student_id=self.student_id,
            twin_version=self.twin_version,
            drum_id=self.drum_id,
            critical_chain=self.critical_chain,
            buffers=self.buffers,
            items=self.items,
            solver_status=solver_status if solver_status is not None else self.solver_status,
            version=self.version,
            state=state,
            created_at=self.created_at,
            updated_at=updated_at,
            last_event_id=last_event_id,
            supersedes_plan_id=self.supersedes_plan_id,
            elevate_time=elevate_time if elevate_time is not None else self.elevate_time,
            assignment_payload=(
                dict(assignment_payload)
                if assignment_payload is not None
                else self.assignment_payload
            ),
        )


def new_plan_id() -> UUID:
    return uuid4()


def solver_status_value(status: SolverStatus | str) -> str:
    return status.value if isinstance(status, SolverStatus) else str(status)
