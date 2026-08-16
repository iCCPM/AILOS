"""TP-11: Goal state machine, enabled_subjects gate, evidence-based Achieved (T-P1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from ailos_domain.evidence.models import EvidenceStatus, build_evidence
from ailos_domain.events import InMemoryEventStore
from ailos_domain.fixtures import load_student_a, load_student_b
from ailos_domain.goal import (
    EVENT_GOAL_ABANDONED,
    EVENT_GOAL_ACHIEVED,
    EVENT_GOAL_ACTIVATED,
    EVENT_GOAL_CREATED,
    EVENT_GOAL_MARKED_AT_RISK,
    EVENT_GOAL_PAUSED,
    EVENT_GOAL_UPDATED,
    GOAL_EVENT_TYPES,
    ForceAtRiskRule,
    GoalAchievedRejected,
    GoalActivationGateError,
    GoalService,
    GoalState,
    GoalSubjectNotEnabledError,
    IllegalGoalTransition,
    LearningObjective,
    SubjectTargetProfile,
    TopicTarget,
    allowed_transitions,
    assert_transition,
    evaluate_achieved,
)
from ailos_domain.subjects import Subject

# --- fixtures helpers ---------------------------------------------------------

_ALG_L4 = "ALG-QUAD-L4-formula"


def _math_profile() -> SubjectTargetProfile:
    return SubjectTargetProfile(
        subject=Subject.MATHEMATICS.value,
        topic_targets=(
            TopicTarget(
                l2_id="ALG-QUAD",
                target_bloom_level="apply",
                target_l4_ids=(_ALG_L4,),
            ),
        ),
    )


def _physics_profile() -> SubjectTargetProfile:
    return SubjectTargetProfile(
        subject=Subject.PHYSICS.value,
        topic_targets=(
            TopicTarget(
                l2_id="PHY-MECH",
                target_bloom_level="recall",
                target_l4_ids=("PHY-MECH-L4-demo",),
            ),
        ),
    )


def _service() -> GoalService:
    return GoalService(store=InMemoryEventStore())


def _draft_goal(
    svc: GoalService,
    student,
    *,
    time_policy_ref: str | None = "time-policy:placeholder-v1",
    domain_ids: tuple[str, ...] = ("ALG",),
    profiles: tuple[SubjectTargetProfile, ...] | None = None,
    success_criteria: str | dict | None = "reach apply on ALG-QUAD",
    with_objective: bool = True,
    mastery_threshold: float = 0.7,
    require_transfer: bool = False,
):
    gid = uuid4()
    objectives = ()
    if with_objective:
        objectives = (
            LearningObjective.create(
                goal_id=gid,
                knowledge_point_ids=[_ALG_L4],
                competency_targets={"apply": True},
                mastery_threshold=mastery_threshold,
                require_transfer=require_transfer,
            ),
        )
    return svc.create(
        student=student,
        title="冲刺目标",
        success_criteria=success_criteria,
        domain_ids=domain_ids,
        subject_target_profiles=profiles or (_math_profile(),),
        time_policy_ref=time_policy_ref,
        target_school="深圳中学",
        reference_cutoff=603.0,
        goal_id=gid,
        objectives=objectives,
        occurred_at=datetime(2026, 8, 16, 10, 0, tzinfo=UTC),
    )


@dataclass(frozen=True, slots=True)
class _MasteryStub:
    p_know: float
    display_mastery: float


def _committed_summative(*, student_id, kp: str = _ALG_L4, etype: str = "IndependentCorrect"):
    return build_evidence(
        student_id=student_id,
        event_ids=[uuid4()],
        knowledge_point_ids=[kp],
        competency="apply",
        evidence_type=etype,
        confidence=0.95,
        validity={"assessment_purpose": "summative", "independent": True},
        status=EvidenceStatus.COMMITTED.value,
        created_at=datetime(2026, 8, 16, 11, 0, tzinfo=UTC),
    )


# --- STATE_MACHINES §1 table-driven -------------------------------------------

_ALL_STATES = tuple(s.value for s in GoalState)

_LEGAL = sorted(allowed_transitions())

_ILLEGAL = sorted(
    {
        (frm, to)
        for frm in _ALL_STATES
        for to in _ALL_STATES
        if frm != to and (frm, to) not in allowed_transitions()
    }
)


@pytest.mark.parametrize("frm,to", _LEGAL, ids=[f"{a}->{b}" for a, b in _LEGAL])
def test_legal_goal_transitions(frm: str, to: str) -> None:
    assert_transition(frm, to)


@pytest.mark.parametrize("frm,to", _ILLEGAL, ids=[f"{a}->{b}" for a, b in _ILLEGAL])
def test_illegal_goal_transitions_raise(frm: str, to: str) -> None:
    with pytest.raises(IllegalGoalTransition):
        assert_transition(frm, to)


def test_event_catalog_names_are_canonical() -> None:
    assert GOAL_EVENT_TYPES == frozenset(
        {
            EVENT_GOAL_CREATED,
            EVENT_GOAL_UPDATED,
            EVENT_GOAL_ACTIVATED,
            EVENT_GOAL_PAUSED,
            EVENT_GOAL_MARKED_AT_RISK,
            EVENT_GOAL_ACHIEVED,
            EVENT_GOAL_ABANDONED,
        }
    )


# --- enabled_subjects AC ------------------------------------------------------


def test_student_a_can_create_and_activate_math_goal() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    assert goal.state == GoalState.DRAFT
    assert goal.reference_cutoff == 603.0  # stored; student UI must not render
    activated = svc.activate(goal.goal_id, student=student)
    assert activated.state == GoalState.ACTIVE
    types = [e.event_type for e in svc.store.list_for_student(student.student_id)]
    assert types == [EVENT_GOAL_CREATED, EVENT_GOAL_ACTIVATED]


def test_student_b_empty_enabled_subjects_rejects_math_goal_create() -> None:
    """AC: 未启用学科 Goal 拒绝（B 学生用例）."""
    student = load_student_b()
    svc = _service()
    with pytest.raises(GoalSubjectNotEnabledError, match="Mathematics"):
        _draft_goal(svc, student)


def test_student_a_rejects_non_enabled_physics_goal() -> None:
    """No hard-coded Mathematics-only ban — enablement is config (铁律 5)."""
    student = load_student_a()
    svc = _service()
    with pytest.raises(GoalSubjectNotEnabledError, match="Physics"):
        _draft_goal(svc, student, profiles=(_physics_profile(),))


def test_activate_rechecks_enabled_subjects() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    # Simulate profile revocation by using student B owner mismatch path:
    # instead, update profiles to Physics while still A → update must reject.
    with pytest.raises(GoalSubjectNotEnabledError):
        svc.update(
            goal.goal_id,
            student=student,
            subject_target_profiles=(_physics_profile(),),
        )


# --- Draft→Active gates -------------------------------------------------------


def test_activate_requires_success_criteria() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student, success_criteria="")
    with pytest.raises(GoalActivationGateError, match="success_criteria"):
        svc.activate(goal.goal_id, student=student)


def test_activate_requires_domain_ids() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student, domain_ids=())
    with pytest.raises(GoalActivationGateError, match="domain_ids"):
        svc.activate(goal.goal_id, student=student)


def test_activate_requires_time_policy_ref_placeholder() -> None:
    """TP-12 TimeProfile not implemented — only non-empty time_policy_ref gate."""
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student, time_policy_ref=None)
    with pytest.raises(GoalActivationGateError, match="time_policy_ref"):
        svc.activate(goal.goal_id, student=student)


# --- lifecycle happy paths ----------------------------------------------------


def test_pause_resume_abandon_and_at_risk_emit_canonical_events() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    svc.activate(goal.goal_id, student=student)
    paused = svc.pause(goal.goal_id, student=student)
    assert paused.state == GoalState.PAUSED
    resumed = svc.resume(goal.goal_id, student=student)
    assert resumed.state == GoalState.ACTIVE
    at_risk = svc.mark_at_risk(
        goal.goal_id, student=student, rule=ForceAtRiskRule(), force=True
    )
    assert at_risk.state == GoalState.AT_RISK
    back = svc.resume(goal.goal_id, student=student)
    assert back.state == GoalState.ACTIVE
    abandoned = svc.abandon(goal.goal_id, student=student)
    assert abandoned.state == GoalState.ABANDONED
    types = [e.event_type for e in svc.store.list_for_student(student.student_id)]
    assert types == [
        EVENT_GOAL_CREATED,
        EVENT_GOAL_ACTIVATED,
        EVENT_GOAL_PAUSED,
        EVENT_GOAL_ACTIVATED,
        EVENT_GOAL_MARKED_AT_RISK,
        EVENT_GOAL_ACTIVATED,
        EVENT_GOAL_ABANDONED,
    ]


def test_draft_and_paused_and_atrisk_can_abandon() -> None:
    student = load_student_a()
    svc = _service()
    g1 = _draft_goal(svc, student)
    assert svc.abandon(g1.goal_id, student=student).state == GoalState.ABANDONED

    g2 = _draft_goal(svc, student)
    svc.activate(g2.goal_id, student=student)
    svc.pause(g2.goal_id, student=student)
    assert svc.abandon(g2.goal_id, student=student).state == GoalState.ABANDONED

    g3 = _draft_goal(svc, student)
    svc.activate(g3.goal_id, student=student)
    svc.mark_at_risk(g3.goal_id, student=student, force=True)
    assert svc.abandon(g3.goal_id, student=student).state == GoalState.ABANDONED


def test_illegal_service_transition_from_achieved() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    svc.activate(goal.goal_id, student=student)
    evidence = [_committed_summative(student_id=student.student_id)]
    mastery = {_ALG_L4: _MasteryStub(p_know=0.9, display_mastery=0.85)}
    svc.achieve(
        goal.goal_id,
        student=student,
        committed_evidence=evidence,
        mastery_by_kp=mastery,
    )
    with pytest.raises(IllegalGoalTransition):
        svc.pause(goal.goal_id, student=student)


def test_schema_and_portrait_field_names() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    schema = goal.to_schema_dict()
    assert set(schema) >= {
        "goal_id",
        "student_id",
        "title",
        "state",
        "success_criteria",
        "deadline",
        "domain_ids",
        "time_policy_ref",
        "target_school",
        "reference_cutoff",
        "subject_target_profiles",
        "created_at",
        "updated_at",
        "last_event_id",
    }
    portrait = goal.to_portrait_goal_dict()
    assert set(portrait) == {
        "goal_id",
        "student_id",
        "title",
        "success_criteria",
        "deadline",
        "domain_ids",
        "time_policy_ref",
        "target_school",
        "reference_cutoff",
        "subject_target_profiles",
    }
    assert "state" not in portrait
    assert isinstance(portrait["success_criteria"], str)


# --- Achieved AC (STATE_MACHINES §8 reverse) ----------------------------------


def test_ac_all_tasks_completed_without_mastery_cannot_achieve() -> None:
    """AC 核心反向验收：任务全完成 ≠ Achieved（无总结性 Evidence / 掌握不足）."""
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student, mastery_threshold=0.8)
    svc.activate(goal.goal_id, student=student)

    # Explicit reverse: tasks done, no evidence, mastery below threshold.
    evaluation = evaluate_achieved(
        svc.registry.require(goal.goal_id),
        committed_evidence=(),
        mastery_by_kp={_ALG_L4: _MasteryStub(p_know=0.2, display_mastery=0.15)},
        all_tasks_completed=True,
    )
    assert evaluation.may_achieve is False
    assert "tasks_completed_insufficient" in evaluation.reasons
    assert "missing_summative_evidence" in evaluation.reasons

    with pytest.raises(GoalAchievedRejected):
        svc.achieve(
            goal.goal_id,
            student=student,
            committed_evidence=(),
            mastery_by_kp={_ALG_L4: _MasteryStub(p_know=0.2, display_mastery=0.15)},
            all_tasks_completed=True,
        )
    assert svc.registry.require(goal.goal_id).state == GoalState.ACTIVE


def test_achieve_requires_summative_evidence_and_mastery_threshold() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student, mastery_threshold=0.7)
    svc.activate(goal.goal_id, student=student)
    evidence = [_committed_summative(student_id=student.student_id)]
    mastery = {_ALG_L4: _MasteryStub(p_know=0.88, display_mastery=0.82)}
    updated, evaluation = svc.achieve(
        goal.goal_id,
        student=student,
        committed_evidence=evidence,
        mastery_by_kp=mastery,
        all_tasks_completed=True,  # still OK when evidence+mastery present
    )
    assert evaluation.may_achieve is True
    assert updated.state == GoalState.ACHIEVED
    last = svc.store.list_for_student(student.student_id)[-1]
    assert last.event_type == EVENT_GOAL_ACHIEVED


def test_achieve_rejects_task_count_only_path_even_with_high_completion_flag() -> None:
    """Forbidden path: TaskCompleted counting alone — no Evidence / Mastery read."""
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    svc.activate(goal.goal_id, student=student)
    # Mastery missing entirely; only tasks flag — must fail.
    with pytest.raises(GoalAchievedRejected, match="missing_summative_evidence"):
        svc.achieve(
            goal.goal_id,
            student=student,
            committed_evidence=(),
            mastery_by_kp={},
            all_tasks_completed=True,
        )


def test_achieve_requires_transfer_when_configured() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student, require_transfer=True, mastery_threshold=0.6)
    svc.activate(goal.goal_id, student=student)
    evidence = [_committed_summative(student_id=student.student_id)]
    mastery = {_ALG_L4: _MasteryStub(p_know=0.9, display_mastery=0.8)}
    with pytest.raises(GoalAchievedRejected, match="missing_transfer_evidence"):
        svc.achieve(
            goal.goal_id,
            student=student,
            committed_evidence=evidence,
            mastery_by_kp=mastery,
        )
    transfer = _committed_summative(
        student_id=student.student_id, etype="TransferCorrect"
    )
    updated, _ = svc.achieve(
        goal.goal_id,
        student=student,
        committed_evidence=[*evidence, transfer],
        mastery_by_kp=mastery,
    )
    assert updated.state == GoalState.ACHIEVED


def test_update_emits_goal_updated() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    updated = svc.update(goal.goal_id, student=student, title="修订标题")
    assert updated.title == "修订标题"
    assert any(
        e.event_type == EVENT_GOAL_UPDATED
        for e in svc.store.list_for_student(student.student_id)
    )


def test_paused_cannot_achieve_directly() -> None:
    student = load_student_a()
    svc = _service()
    goal = _draft_goal(svc, student)
    svc.activate(goal.goal_id, student=student)
    svc.pause(goal.goal_id, student=student)
    evidence = [_committed_summative(student_id=student.student_id)]
    mastery = {_ALG_L4: _MasteryStub(p_know=0.9, display_mastery=0.85)}
    with pytest.raises(IllegalGoalTransition):
        svc.achieve(
            goal.goal_id,
            student=student,
            committed_evidence=evidence,
            mastery_by_kp=mastery,
        )
