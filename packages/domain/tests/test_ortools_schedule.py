"""TP-12: OR-Tools window loading, CCPM §5 禁区, infeasible-on-overlap (T-T1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.time import (
    FORBIDDEN_FILLER_KINDS,
    FORBIDDEN_OBJECTIVE,
    OBJECTIVE_POLICY,
    BufferPlaceholderInterval,
    DeclaredSchoolOccupancy,
    DeclaredWindow,
    FragmentSlot,
    ScheduleInfeasibleError,
    ScheduleInputError,
    ScheduleItemKind,
    ScheduleTask,
    SchedulingRequest,
    SolverStatus,
    TimeProfile,
    WeeklyRule,
    assert_ortools_role_pins,
    expand_availability,
    load_windows_with_ortools,
    scan_time_package_for_forbidden_snippets,
    subtract_school_occupancy,
)


def _profile_with_windows(*windows: DeclaredWindow) -> tuple[TimeProfile, tuple[DeclaredWindow, ...]]:  # noqa: E501
    """Build a profile; pass pre-expanded windows to the request (tests control shape)."""
    profile = TimeProfile(time_policy_id="time-policy:a", student_id=STUDENT_A_ID)
    return profile, windows


def _mon_evening() -> DeclaredWindow:
    return DeclaredWindow(
        start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
        end=datetime(2026, 8, 17, 20, 0, tzinfo=UTC),
        source="weekly",
    )


def _chain_task(
    task_id: str,
    minutes: int,
    *,
    preds: tuple[str, ...] = (),
    is_drum: bool = False,
    kp: str = "ALG-QUAD-L4-formula",
) -> ScheduleTask:
    return ScheduleTask(
        task_id=task_id,
        duration_minutes=minutes,
        kind=ScheduleItemKind.CHAIN_LEARN,
        knowledge_point_ids=(kp,),
        predecessors=preds,
        is_drum=is_drum,
    )


# --- CCPM §5 禁区执法 ---------------------------------------------------------


def test_forbidden_zone_source_scan_clean() -> None:
    assert_ortools_role_pins()
    assert scan_time_package_for_forbidden_snippets() == []
    assert FORBIDDEN_OBJECTIVE == "maximize_completion"
    assert OBJECTIVE_POLICY.startswith("minimize_drum")
    assert "MiscPractice" in FORBIDDEN_FILLER_KINDS


def test_forbidden_ortools_must_not_pick_knowledge_points() -> None:
    """禁区1: KP 集合必须外部传入；缺 KP 的链任务拒绝."""
    with pytest.raises(ScheduleInputError, match="knowledge_point_ids"):
        ScheduleTask(
            task_id="t1",
            duration_minutes=30,
            kind=ScheduleItemKind.CHAIN_LEARN,
            knowledge_point_ids=(),
        )


def test_forbidden_non_chain_gap_filler_rejected() -> None:
    """禁区3: 不得用非链刷题填充空隙."""
    profile, windows = _profile_with_windows(_mon_evening())
    filler = ScheduleTask(
        task_id="busy",
        duration_minutes=30,
        kind=ScheduleItemKind.CHAIN_LEARN,
        knowledge_point_ids=("SOME-KP",),
    )
    with pytest.raises(ScheduleInputError, match="non-chain"):
        SchedulingRequest(
            time_profile=profile,
            tasks=(filler,),
            chain_task_ids=frozenset(),  # not on chain
            available_windows=windows,
        )


def test_forbidden_misc_practice_kind_not_constructible() -> None:
    with pytest.raises(ValueError):
        ScheduleItemKind("MiscPractice")


def test_objective_is_minimize_not_completion_maximize() -> None:
    """禁区2: 目标函数钉政策；solver 源码含 Minimize、不含 Maximize( 调用."""
    solver_src = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "ailos_domain"
        / "time"
        / "solver.py"
    ).read_text(encoding="utf-8")
    assert "model.Minimize(" in solver_src
    # Strip comments/docstrings roughly: no CP-SAT Maximize call.
    code_lines = [
        ln
        for ln in solver_src.splitlines()
        if not ln.strip().startswith("#") and '"""' not in ln
    ]
    joined = "\n".join(code_lines)
    assert "Maximize(" not in joined
    assert OBJECTIVE_POLICY == "minimize_drum_completion_then_red_buffer_exposure"


# --- Feasible happy path ------------------------------------------------------


def test_feasible_assignment_respects_precedence_and_school() -> None:
    profile = TimeProfile(
        time_policy_id="time-policy:a",
        student_id=STUDENT_A_ID,
        weekly_rules=(WeeklyRule(weekday=0, start_minute=18 * 60, end_minute=21 * 60),),
    )
    horizon_start = datetime(2026, 8, 17, 0, 0, tzinfo=UTC)
    horizon_end = horizon_start + timedelta(days=1)
    windows = expand_availability(
        profile, horizon_start=horizon_start, horizon_end=horizon_end
    )
    school = (
        DeclaredSchoolOccupancy(
            occupancy_id="school-dinner-study",
            start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
            end=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
        ),
    )
    free = subtract_school_occupancy(windows, school)
    assert free[0].start == datetime(2026, 8, 17, 19, 0, tzinfo=UTC)

    t1 = _chain_task("t1", 30, is_drum=True)
    t2 = _chain_task("t2", 30, preds=("t1",))
    req = SchedulingRequest(
        time_profile=profile,
        tasks=(t1, t2),
        chain_task_ids=frozenset({"t1", "t2"}),
        available_windows=windows,
        school_occupancy=school,
        buffer_placeholders=(
            BufferPlaceholderInterval(buffer_id="buf-review", duration_minutes=30),
        ),
    )
    solution = load_windows_with_ortools(req)
    assert solution.is_feasible
    assert solution.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    by_id = {a.task_id: a for a in solution.assignments}
    assert by_id["t1"].end <= by_id["t2"].start
    for assignment in solution.assignments:
        assert assignment.start >= datetime(2026, 8, 17, 19, 0, tzinfo=UTC)
        assert not school[0].intersects(assignment.start, assignment.end)


# --- T-T1 冲突计划失败（表驱动）-----------------------------------------------

_CONFLICT_CASES = [
    pytest.param(
        "capacity_insufficient",
        dict(
            windows=(
                DeclaredWindow(
                    start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
                    end=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
                    source="weekly",
                ),
            ),
            school=(),
            tasks=(
                _chain_task("a", 40, is_drum=True),
                _chain_task("b", 40, preds=("a",)),
            ),
            buffers=(),
        ),
        id="capacity_insufficient",
    ),
    pytest.param(
        "school_shrinks_below_demand",
        dict(
            windows=(
                DeclaredWindow(
                    start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
                    end=datetime(2026, 8, 17, 20, 0, tzinfo=UTC),
                    source="weekly",
                ),
            ),
            school=(
                DeclaredSchoolOccupancy(
                    occupancy_id="exam-block",
                    start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
                    end=datetime(2026, 8, 17, 19, 30, tzinfo=UTC),
                ),
            ),
            tasks=(_chain_task("only", 60, is_drum=True),),
            buffers=(),
        ),
        id="school_occupancy_hard_constraint",
    ),
    pytest.param(
        "task_fits_no_single_window",
        dict(
            windows=(
                DeclaredWindow(
                    start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
                    end=datetime(2026, 8, 17, 18, 40, tzinfo=UTC),
                    source="fragment",
                ),
                DeclaredWindow(
                    start=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
                    end=datetime(2026, 8, 17, 19, 40, tzinfo=UTC),
                    source="fragment",
                ),
            ),
            school=(),
            tasks=(_chain_task("long", 50, is_drum=True),),
            buffers=(),
        ),
        id="no_contiguous_window",
    ),
    pytest.param(
        "buffer_plus_chain_overflow",
        dict(
            windows=(
                DeclaredWindow(
                    start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
                    end=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
                    source="weekly",
                ),
            ),
            school=(),
            tasks=(_chain_task("c1", 40, is_drum=True),),
            buffers=(
                BufferPlaceholderInterval(
                    buffer_id="red-buf", duration_minutes=30, is_red=True
                ),
            ),
        ),
        id="buffer_not_silently_dropped",
    ),
]


@pytest.mark.parametrize("reason_key,payload", _CONFLICT_CASES)
def test_conflict_plan_fails_table(reason_key: str, payload: dict) -> None:
    """AC / T-T1: 重叠/容量不足 → Infeasible，禁止静默截断硬塞."""
    profile, _ = _profile_with_windows()
    tasks = payload["tasks"]
    req = SchedulingRequest(
        time_profile=profile,
        tasks=tasks,
        chain_task_ids=frozenset(t.task_id for t in tasks),
        available_windows=payload["windows"],
        school_occupancy=payload["school"],
        buffer_placeholders=payload["buffers"],
    )
    with pytest.raises(ScheduleInfeasibleError) as excinfo:
        load_windows_with_ortools(req)
    assert excinfo.value.reasons
    # Soft-check: returning without raise must also be INFEASIBLE (no silent assign).
    soft = load_windows_with_ortools(req, raise_on_infeasible=False)
    assert soft.status == SolverStatus.INFEASIBLE
    assert soft.assignments == ()
    assert reason_key  # keep param name used for ids


def test_system_task_never_assigned_into_school_slot() -> None:
    profile, windows = _profile_with_windows(
        DeclaredWindow(
            start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
            end=datetime(2026, 8, 17, 20, 0, tzinfo=UTC),
            source="weekly",
        )
    )
    school = (
        DeclaredSchoolOccupancy(
            occupancy_id="class",
            start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
            end=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
        ),
    )
    req = SchedulingRequest(
        time_profile=profile,
        tasks=(_chain_task("t", 30, is_drum=True),),
        chain_task_ids=frozenset({"t"}),
        available_windows=windows,
        school_occupancy=school,
    )
    sol = load_windows_with_ortools(req)
    assert sol.assignments[0].start >= school[0].end


def test_no_plan_generated_event_type_in_time_package() -> None:
    """PlanGenerated 属 TP-13；本 TP 不发计划事件."""
    time_dir = Path(__file__).resolve().parents[1] / "src" / "ailos_domain" / "time"
    for path in time_dir.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "PlanGenerated" not in text
        assert "EventEnvelope" not in text


def test_declared_fragment_profile_feeds_solver() -> None:
    profile = TimeProfile(
        time_policy_id="time-policy:frag",
        student_id=STUDENT_A_ID,
        fragment_slots=(
            FragmentSlot(
                start=datetime(2026, 8, 17, 9, 0, tzinfo=UTC),
                end=datetime(2026, 8, 17, 10, 0, tzinfo=UTC),
            ),
        ),
    )
    windows = expand_availability(
        profile,
        horizon_start=datetime(2026, 8, 17, 0, 0, tzinfo=UTC),
        horizon_end=datetime(2026, 8, 18, 0, 0, tzinfo=UTC),
    )
    req = SchedulingRequest(
        time_profile=profile,
        tasks=(_chain_task("t", 45, is_drum=True),),
        chain_task_ids=frozenset({"t"}),
        available_windows=windows,
    )
    sol = load_windows_with_ortools(req)
    assert sol.is_feasible
    assert sol.assignments[0].knowledge_point_ids == ("ALG-QUAD-L4-formula",)
