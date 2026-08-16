"""OR-Tools CP-SAT window loader — DETERMINISTIC_AI_BOUNDARY §1.1 + CCPM §5.

Approved dependency: ortools (scheduling only). Does not select knowledge points,
does not maximize completion, does not invent non-chain gap fillers.

Objective: minimize Drum completion time, then minimize red-buffer exposure.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any, Sequence

from ortools.sat.python import cp_model

from ailos_domain.time.occupancy import (
    DeclaredSchoolOccupancy,
    subtract_school_occupancy,
)
from ailos_domain.time.profile import DeclaredWindow, total_available_minutes
from ailos_domain.time.schedule import (
    ScheduleTask,
    SchedulingRequest,
    all_schedulable_tasks,
)

# Secondary weight: red exposure is lexicographically after drum end.
_RED_EXPOSURE_SCALE = 1
_DRUM_END_SCALE = 1_000_000


class SolverStatus(StrEnum):
    OPTIMAL = "OPTIMAL"
    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    MODEL_INVALID = "MODEL_INVALID"
    UNKNOWN = "UNKNOWN"


class ScheduleInfeasibleError(ValueError):
    """Capacity/overlap/precedence makes the request infeasible — never silent truncate."""

    def __init__(self, message: str, *, reasons: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.reasons = reasons


@dataclass(frozen=True, slots=True)
class SlotAssignment:
    task_id: str
    start: datetime
    end: datetime
    knowledge_point_ids: tuple[str, ...]
    kind: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "kind": self.kind,
        }


@dataclass(frozen=True, slots=True)
class ScheduleSolution:
    status: SolverStatus
    assignments: tuple[SlotAssignment, ...]
    drum_completion_minute: int | None
    red_buffer_exposure: int
    objective_value: int | None
    free_windows_used: tuple[DeclaredWindow, ...]

    @property
    def is_feasible(self) -> bool:
        return self.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "assignments": [a.to_dict() for a in self.assignments],
            "drum_completion_minute": self.drum_completion_minute,
            "red_buffer_exposure": self.red_buffer_exposure,
            "objective_value": self.objective_value,
            "free_windows_used": [w.to_dict() for w in self.free_windows_used],
        }


def load_windows_with_ortools(
    request: SchedulingRequest,
    *,
    raise_on_infeasible: bool = True,
) -> ScheduleSolution:
    """Assign chain∪buffer tasks into TimeProfile windows minus school occupancy.

    Returns slot assignments or INFEASIBLE. Never silently drops tasks/buffers.
    """
    tasks = all_schedulable_tasks(request)
    free = subtract_school_occupancy(request.available_windows, request.school_occupancy)

    demand = sum(t.duration_minutes for t in tasks)
    capacity = total_available_minutes(free)
    if demand > capacity:
        solution = ScheduleSolution(
            status=SolverStatus.INFEASIBLE,
            assignments=(),
            drum_completion_minute=None,
            red_buffer_exposure=0,
            objective_value=None,
            free_windows_used=free,
        )
        if raise_on_infeasible:
            raise ScheduleInfeasibleError(
                f"capacity insufficient: demand={demand}m > available={capacity}m",
                reasons=("capacity_insufficient",),
            )
        return solution

    if not tasks:
        return ScheduleSolution(
            status=SolverStatus.OPTIMAL,
            assignments=(),
            drum_completion_minute=None,
            red_buffer_exposure=0,
            objective_value=0,
            free_windows_used=free,
        )

    if not free:
        solution = ScheduleSolution(
            status=SolverStatus.INFEASIBLE,
            assignments=(),
            drum_completion_minute=None,
            red_buffer_exposure=0,
            objective_value=None,
            free_windows_used=(),
        )
        if raise_on_infeasible:
            raise ScheduleInfeasibleError(
                "no free windows after school occupancy subtraction",
                reasons=("no_free_windows",),
            )
        return solution

    origin = min(w.start for w in free)
    horizon_end = max(w.end for w in free)
    horizon = int((horizon_end - origin).total_seconds() // 60)
    if horizon <= 0:
        raise ScheduleInfeasibleError("degenerate horizon", reasons=("degenerate_horizon",))

    model = cp_model.CpModel()
    starts: dict[str, cp_model.IntVar] = {}
    ends: dict[str, cp_model.IntVar] = {}
    intervals: list[cp_model.IntervalVar] = []
    task_by_id = {t.task_id: t for t in tasks}

    # Free windows as allowed domains for starts (task must fit entirely in one window).
    for task in tasks:
        dur = task.duration_minutes
        allowed_starts: list[int] = []
        for window in free:
            w0 = int((window.start - origin).total_seconds() // 60)
            w1 = int((window.end - origin).total_seconds() // 60)
            if w1 - w0 >= dur:
                allowed_starts.extend(range(w0, w1 - dur + 1))
        if not allowed_starts:
            solution = ScheduleSolution(
                status=SolverStatus.INFEASIBLE,
                assignments=(),
                drum_completion_minute=None,
                red_buffer_exposure=0,
                objective_value=None,
                free_windows_used=free,
            )
            if raise_on_infeasible:
                raise ScheduleInfeasibleError(
                    f"task {task.task_id!r} duration {dur}m fits no free window",
                    reasons=("task_fits_no_window", task.task_id),
                )
            return solution

        start = model.NewIntVarFromDomain(
            cp_model.Domain.FromValues(allowed_starts), f"start_{task.task_id}"
        )
        end = model.NewIntVar(0, horizon, f"end_{task.task_id}")
        model.Add(end == start + dur)
        interval = model.NewIntervalVar(start, dur, end, f"iv_{task.task_id}")
        starts[task.task_id] = start
        ends[task.task_id] = end
        intervals.append(interval)

    model.AddNoOverlap(intervals)

    for task in tasks:
        for pred in task.predecessors:
            model.Add(ends[pred] <= starts[task.task_id])

    # Objective: minimize drum completion, then red-buffer exposure (NOT maximize completion).
    drum_tasks = [t for t in tasks if t.is_drum]
    if drum_tasks:
        drum_end = model.NewIntVar(0, horizon, "drum_end")
        model.AddMaxEquality(drum_end, [ends[t.task_id] for t in drum_tasks])
    else:
        # Fallback: use max end of chain tasks (still minimize makespan of chain, not count).
        chain_ends = [
            ends[t.task_id] for t in tasks if t.task_id in request.chain_task_ids
        ]
        drum_end = model.NewIntVar(0, horizon, "drum_end")
        if chain_ends:
            model.AddMaxEquality(drum_end, chain_ends)
        else:
            model.Add(drum_end == 0)

    red_terms: list[cp_model.LinearExpr] = []
    for task in tasks:
        if task.red_buffer_weight > 0:
            # Exposure proxy: weight * end minute (later placement → higher exposure).
            red_terms.append(ends[task.task_id] * task.red_buffer_weight)

    if red_terms:
        red_sum = model.NewIntVar(0, horizon * sum(t.red_buffer_weight for t in tasks), "red")
        model.Add(red_sum == sum(red_terms))
    else:
        red_sum = model.NewConstant(0)

    # Lexicographic via scaled sum — completion-count maximization is forbidden.
    model.Minimize(drum_end * _DRUM_END_SCALE + red_sum * _RED_EXPOSURE_SCALE)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    status_code = solver.Solve(model)
    status = _map_status(status_code)

    if status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
        solution = ScheduleSolution(
            status=SolverStatus.INFEASIBLE,
            assignments=(),
            drum_completion_minute=None,
            red_buffer_exposure=0,
            objective_value=None,
            free_windows_used=free,
        )
        if raise_on_infeasible:
            raise ScheduleInfeasibleError(
                f"OR-Tools status={status.value}",
                reasons=("ortools_infeasible", status.value),
            )
        return solution

    assignments: list[SlotAssignment] = []
    for task in tasks:
        start_m = solver.Value(starts[task.task_id])
        end_m = solver.Value(ends[task.task_id])
        start_dt = origin + timedelta(minutes=start_m)
        end_dt = origin + timedelta(minutes=end_m)
        _assert_not_in_school(start_dt, end_dt, request.school_occupancy)
        assignments.append(
            SlotAssignment(
                task_id=task.task_id,
                start=start_dt,
                end=end_dt,
                knowledge_point_ids=task.knowledge_point_ids,
                kind=task.kind.value,
            )
        )

    return ScheduleSolution(
        status=status,
        assignments=tuple(sorted(assignments, key=lambda a: a.start)),
        drum_completion_minute=solver.Value(drum_end),
        red_buffer_exposure=solver.Value(red_sum),
        objective_value=int(solver.ObjectiveValue()),
        free_windows_used=free,
    )


def _assert_not_in_school(
    start: datetime,
    end: datetime,
    school: Sequence[DeclaredSchoolOccupancy],
) -> None:
    for block in school:
        if block.intersects(start, end):
            raise ScheduleInfeasibleError(
                f"assignment [{start.isoformat()}, {end.isoformat()}) "
                f"intersects school occupancy {block.occupancy_id!r}",
                reasons=("school_slot_violation", block.occupancy_id),
            )


def _map_status(code: int) -> SolverStatus:
    if code == cp_model.OPTIMAL:
        return SolverStatus.OPTIMAL
    if code == cp_model.FEASIBLE:
        return SolverStatus.FEASIBLE
    if code == cp_model.INFEASIBLE:
        return SolverStatus.INFEASIBLE
    if code == cp_model.MODEL_INVALID:
        return SolverStatus.MODEL_INVALID
    return SolverStatus.UNKNOWN


# --- Architecture pins (imported by tests) ------------------------------------

OBJECTIVE_POLICY = (
    "minimize_drum_completion_then_red_buffer_exposure"
)
FORBIDDEN_OBJECTIVE = "maximize_completion"
ORTOOLS_ROLE = "window_loading_and_conflict_detection_only"
