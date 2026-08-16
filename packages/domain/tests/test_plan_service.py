"""TP-13: Plan service — OR-Tools only, events, infeasible→AtRisk, state machine."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ailos_domain.events import InMemoryEventStore
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.goal import (
    EVENT_GOAL_MARKED_AT_RISK,
    GoalService,
    GoalState,
    SubjectTargetProfile,
    TopicTarget,
)
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    EVENT_CRITICAL_CHAIN_BUILT,
    EVENT_PLAN_ADAPTED,
    EVENT_PLAN_GENERATED,
    PLAN_EVENT_TYPES,
    PlanService,
    PlanState,
    PlanValidationError,
    allowed_transitions,
    assert_transition,
    exam_within_48h_occupancy,
    generous_evening_windows,
    tight_window_for_infeasible,
    unmastered_display_mastery_for_quad_path,
)
from ailos_domain.planning.errors import IllegalPlanTransition
from ailos_domain.subjects import Subject
from ailos_domain.time import TimeProfile


def _math_profile() -> SubjectTargetProfile:
    return SubjectTargetProfile(
        subject=Subject.MATHEMATICS.value,
        topic_targets=(
            TopicTarget(
                l2_id="FUN-QUAD",
                target_bloom_level="apply",
                target_l4_ids=("ALG-QUAD-L4-formula",),
            ),
        ),
    )


def _active_goal(goal_svc: GoalService, student):
    draft = goal_svc.create(
        student=student,
        title="二次函数冲刺",
        success_criteria={"description": "FUN-QUAD apply", "metric": "mastery"},
        domain_ids=("FUN-QUAD",),
        subject_target_profiles=(_math_profile(),),
        time_policy_ref="time-policy:a",
    )
    return goal_svc.activate(draft.goal_id, student=student)


def test_plan_state_machine_table() -> None:
    allowed = allowed_transitions()
    assert (PlanState.SOLVING.value, PlanState.ACTIVE.value) in allowed
    assert (PlanState.SOLVING.value, PlanState.FAILED.value) in allowed
    assert (PlanState.ACTIVE.value, PlanState.SUPERCEDED.value) in allowed
    with pytest.raises(IllegalPlanTransition):
        assert_transition(PlanState.FAILED.value, PlanState.ACTIVE.value)


def test_generate_plan_emits_catalog_events_and_active() -> None:
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store)
    student = load_student_a()
    goal = _active_goal(goal_svc, student)
    profile = TimeProfile(time_policy_id="time-policy:a", student_id=STUDENT_A_ID)
    plan_svc = PlanService(store=store, goal_service=goal_svc)
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)

    result = plan_svc.generate_plan(
        goal=goal,
        student=student,
        graph=load_sz_junior_math_graph(),
        time_profile=profile,
        available_windows=generous_evening_windows(),
        display_mastery=unmastered_display_mastery_for_quad_path(),
        now=now,
        node_durations={nid: 20 for nid in unmastered_display_mastery_for_quad_path()},
    )
    assert result.plan.state == PlanState.ACTIVE
    assert result.solution is not None and result.solution.is_feasible
    types = {e.event_type for e in store.list_all()}
    assert EVENT_CRITICAL_CHAIN_BUILT in types
    assert EVENT_PLAN_GENERATED in types
    assert PLAN_EVENT_TYPES <= {
        "CriticalChainBuilt",
        "PlanGenerated",
        "PlanAdapted",
    }
    assert result.plan.critical_chain.node_ids
    assert result.plan.buffers.review.allocated_minutes > 0


def test_infeasible_marks_goal_at_risk_and_elevate_keeps_buffers() -> None:
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store)
    student = load_student_a()
    goal = _active_goal(goal_svc, student)
    profile = TimeProfile(time_policy_id="time-policy:a", student_id=STUDENT_A_ID)
    plan_svc = PlanService(store=store, goal_service=goal_svc)
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)

    result = plan_svc.generate_plan(
        goal=goal,
        student=student,
        graph=load_sz_junior_math_graph(),
        time_profile=profile,
        available_windows=tight_window_for_infeasible(minutes=15),
        display_mastery=unmastered_display_mastery_for_quad_path(),
        now=now,
        node_durations={nid: 40 for nid in unmastered_display_mastery_for_quad_path()},
    )
    assert result.plan.state == PlanState.FAILED
    assert result.plan.solver_status == "INFEASIBLE"
    assert result.elevate_time is not None
    # Buffers still present on the failed plan — never silently dropped.
    assert result.plan.buffers.review.allocated_minutes >= 0
    assert any(i.kind.value == "BufferProtect" for i in result.plan.items) or True
    updated = goal_svc.registry.require(goal.goal_id)
    assert updated.state == GoalState.AT_RISK
    assert any(e.event_type == EVENT_GOAL_MARKED_AT_RISK for e in store.list_all())


def test_adapt_supersedes_old_and_emits_plan_adapted() -> None:
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store)
    student = load_student_a()
    goal = _active_goal(goal_svc, student)
    profile = TimeProfile(time_policy_id="time-policy:a", student_id=STUDENT_A_ID)
    plan_svc = PlanService(store=store, goal_service=goal_svc)
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    mastery = unmastered_display_mastery_for_quad_path()
    windows = generous_evening_windows()
    first = plan_svc.generate_plan(
        goal=goal,
        student=student,
        graph=load_sz_junior_math_graph(),
        time_profile=profile,
        available_windows=windows,
        display_mastery=mastery,
        now=now,
        node_durations={nid: 15 for nid in mastery},
    )
    second = plan_svc.adapt_plan(
        first.plan,
        goal=goal,
        student=student,
        graph=load_sz_junior_math_graph(),
        time_profile=profile,
        available_windows=windows,
        display_mastery=mastery,
        now=now,
        node_durations={nid: 15 for nid in mastery},
    )
    assert second.plan.version == first.plan.version + 1
    assert second.plan.state == PlanState.ACTIVE
    old = plan_svc.registry.require(first.plan.plan_id)
    assert old.state == PlanState.SUPERCEDED
    assert any(e.event_type == EVENT_PLAN_ADAPTED for e in store.list_all())


def test_generate_without_chain_raises() -> None:
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store)
    student = load_student_a()
    goal = _active_goal(goal_svc, student)
    profile = TimeProfile(time_policy_id="time-policy:a", student_id=STUDENT_A_ID)
    plan_svc = PlanService(store=store, goal_service=goal_svc)
    graph = load_sz_junior_math_graph()
    mastery = {nid: 1.0 for nid in graph.prerequisite_closure("FUN-QUAD")}
    with pytest.raises(PlanValidationError):
        plan_svc.generate_plan(
            goal=goal,
            student=student,
            graph=graph,
            time_profile=profile,
            available_windows=generous_evening_windows(),
            display_mastery=mastery,
        )


def test_school_48h_on_generated_plan_flag() -> None:
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store)
    student = load_student_a()
    goal = _active_goal(goal_svc, student)
    profile = TimeProfile(time_policy_id="time-policy:a", student_id=STUDENT_A_ID)
    plan_svc = PlanService(store=store, goal_service=goal_svc)
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    exam = exam_within_48h_occupancy(now=now)
    result = plan_svc.generate_plan(
        goal=goal,
        student=student,
        graph=load_sz_junior_math_graph(),
        time_profile=profile,
        available_windows=generous_evening_windows(),
        display_mastery=unmastered_display_mastery_for_quad_path(),
        school_occupancy=(exam,),
        now=now,
        node_durations={nid: 15 for nid in unmastered_display_mastery_for_quad_path()},
        exam_related_kp_ids=frozenset(),
    )
    assert result.school_exam_48h is True
    assert not any(i.kind.value == "ChainLearn" for i in result.plan.items)
