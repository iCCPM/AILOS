"""OR-Tools scheduling inputs — CCPM §5 (scheduling only; no Plan aggregate).

Knowledge points and chain membership are supplied by callers. OR-Tools must not
select knowledge or invent non-chain filler tasks.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Sequence

from ailos_domain.time.occupancy import DeclaredSchoolOccupancy
from ailos_domain.time.profile import DeclaredWindow, TimeProfile, TimeProfileError


class ScheduleItemKind(StrEnum):
    """CCPM §6 item types — no MiscPractice / gap-filler."""

    CHAIN_LEARN = "ChainLearn"
    RECALL = "Recall"
    REASSESS = "Reassess"
    BUFFER_PROTECT = "BufferProtect"
    REST = "Rest"


# Kinds that may carry empty knowledge_point_ids.
_KP_OPTIONAL_KINDS = frozenset(
    {ScheduleItemKind.BUFFER_PROTECT.value, ScheduleItemKind.REST.value}
)

ALLOWED_SCHEDULE_KINDS: frozenset[str] = frozenset(k.value for k in ScheduleItemKind)

# Architecture pin: these names must never appear as schedulable kinds.
FORBIDDEN_FILLER_KINDS: frozenset[str] = frozenset(
    {
        "MiscPractice",
        "FillGap",
        "GapFiller",
        "BusyWork",
        "MaximizeCompletion",
    }
)


class ScheduleInputError(TimeProfileError):
    """Illegal scheduling request (禁区 / validation)."""


@dataclass(frozen=True, slots=True)
class ScheduleTask:
    """External task unit for window loading. KP set is caller-provided."""

    task_id: str
    duration_minutes: int
    kind: ScheduleItemKind
    knowledge_point_ids: tuple[str, ...] = ()
    predecessors: tuple[str, ...] = ()
    is_drum: bool = False
    # Weight for secondary objective: red-buffer exposure minutes contribution.
    red_buffer_weight: int = 0

    def __post_init__(self) -> None:
        if not self.task_id.strip():
            raise ScheduleInputError("task_id must be non-empty")
        if self.duration_minutes <= 0:
            raise ScheduleInputError("duration_minutes must be positive")
        if self.kind.value not in ALLOWED_SCHEDULE_KINDS:
            raise ScheduleInputError(f"illegal kind {self.kind!r}")
        if self.kind.value in FORBIDDEN_FILLER_KINDS:
            raise ScheduleInputError(f"forbidden filler kind {self.kind.value!r}")
        object.__setattr__(self, "knowledge_point_ids", tuple(self.knowledge_point_ids))
        object.__setattr__(self, "predecessors", tuple(self.predecessors))
        if (
            self.kind.value not in _KP_OPTIONAL_KINDS
            and not self.knowledge_point_ids
        ):
            raise ScheduleInputError(
                f"task {self.task_id!r} kind {self.kind.value} requires "
                "caller-supplied knowledge_point_ids (OR-Tools must not pick KPs)"
            )
        if self.red_buffer_weight < 0:
            raise ScheduleInputError("red_buffer_weight must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "duration_minutes": self.duration_minutes,
            "kind": self.kind.value,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "predecessors": list(self.predecessors),
            "is_drum": self.is_drum,
            "red_buffer_weight": self.red_buffer_weight,
        }


@dataclass(frozen=True, slots=True)
class BufferPlaceholderInterval:
    """Buffer block as a placeholder interval (CCPM §5 input)."""

    buffer_id: str
    duration_minutes: int
    is_red: bool = False
    label: str | None = None

    def __post_init__(self) -> None:
        if not self.buffer_id.strip():
            raise ScheduleInputError("buffer_id must be non-empty")
        if self.duration_minutes <= 0:
            raise ScheduleInputError("buffer duration_minutes must be positive")

    def as_task(self) -> ScheduleTask:
        return ScheduleTask(
            task_id=self.buffer_id,
            duration_minutes=self.duration_minutes,
            kind=ScheduleItemKind.BUFFER_PROTECT,
            knowledge_point_ids=(),
            red_buffer_weight=self.duration_minutes if self.is_red else 0,
        )


@dataclass(frozen=True, slots=True)
class SchedulingRequest:
    """OR-Tools input bundle. Chain membership is external — solver never invents tasks."""

    time_profile: TimeProfile
    tasks: tuple[ScheduleTask, ...]
    chain_task_ids: frozenset[str]
    available_windows: tuple[DeclaredWindow, ...]
    school_occupancy: tuple[DeclaredSchoolOccupancy, ...] = ()
    buffer_placeholders: tuple[BufferPlaceholderInterval, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tasks", tuple(self.tasks))
        object.__setattr__(self, "chain_task_ids", frozenset(self.chain_task_ids))
        object.__setattr__(self, "available_windows", tuple(self.available_windows))
        object.__setattr__(self, "school_occupancy", tuple(self.school_occupancy))
        object.__setattr__(self, "buffer_placeholders", tuple(self.buffer_placeholders))
        validate_scheduling_request(self)


def validate_scheduling_request(req: SchedulingRequest) -> None:
    """Enforce CCPM §5 禁区 before calling the solver."""
    ids = [t.task_id for t in req.tasks]
    if len(ids) != len(set(ids)):
        raise ScheduleInputError("duplicate task_id in request")

    for task in req.tasks:
        if task.kind.value in FORBIDDEN_FILLER_KINDS:
            raise ScheduleInputError(f"forbidden filler kind {task.kind.value}")
        # Non-chain tasks may only be buffer/rest (空隙不得用非链刷题填充).
        if task.task_id not in req.chain_task_ids:
            if task.kind not in (
                ScheduleItemKind.BUFFER_PROTECT,
                ScheduleItemKind.REST,
            ):
                raise ScheduleInputError(
                    f"non-chain task {task.task_id!r} kind {task.kind.value} "
                    "cannot fill schedule gaps (CCPM §5)"
                )
        for pred in task.predecessors:
            if pred not in ids:
                raise ScheduleInputError(
                    f"predecessor {pred!r} of {task.task_id!r} not in task set"
                )

    for buf in req.buffer_placeholders:
        if buf.buffer_id in ids:
            raise ScheduleInputError(
                f"buffer_id {buf.buffer_id!r} collides with task_id"
            )


def all_schedulable_tasks(req: SchedulingRequest) -> tuple[ScheduleTask, ...]:
    extras = tuple(b.as_task() for b in req.buffer_placeholders)
    return req.tasks + extras
