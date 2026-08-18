"""TP-14: LearningTask / StudySession state machines; Completed ≠ Mastery (T-P3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from ailos_domain.events import InMemoryEventStore
from ailos_domain.evidence import EvidencePipeline, MasteryUpdateForbiddenError
from ailos_domain.fixtures import load_student_a
from ailos_domain.forgetting import FsrsServiceError, apply_review_from_evidence
from ailos_domain.goal import (
    GoalService,
    GoalState,
    LearningObjective,
    SubjectTargetProfile,
    TopicTarget,
)
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.learning import (
    EVENT_STUDY_SESSION_ENDED,
    EVENT_STUDY_SESSION_STARTED,
    EVENT_TASK_ASSIGNED,
    EVENT_TASK_COMPLETED,
    EVENT_TASK_EXPIRED,
    EVENT_TASK_SKIPPED,
    EVENT_TASK_STARTED,
    TASK_SESSION_EVENT_TYPES,
    IllegalTaskTransition,
    LearningService,
    SkipNotConfirmed,
    TaskCompletedImmutable,
    TaskState,
    TaskType,
    allowed_transitions,
    assert_transition,
)
from ailos_domain.mastery import (
    MasteryServiceError,
    apply_observation_from_evidence,
    on_task_completed,
    take_snapshot,
)
from ailos_domain.mastery import (
    initial_state as bkt_initial,
)
from ailos_domain.subjects import Subject

_ALG_L4 = "ALG-QUAD-L4-formula"
_T0 = datetime(2026, 8, 16, 10, 0, tzinfo=UTC)


def _svc(*, with_goal: bool = False) -> tuple[LearningService, object]:
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store) if with_goal else None
    return LearningService(store=store, goal_service=goal_svc), load_student_a()


def _assign_available(svc: LearningService, student, **kw):
    return svc.assign(
        student=student,
        task_type=TaskType.NEW,
        knowledge_point_ids=[_ALG_L4],
        estimated_minutes=25,
        initial_state=TaskState.AVAILABLE,
        occurred_at=_T0,
        **kw,
    )


# --- STATE_MACHINES §2 table-driven -------------------------------------------

_ALL_STATES = tuple(s.value for s in TaskState)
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
def test_legal_task_transitions(frm: str, to: str) -> None:
    assert_transition(frm, to)


@pytest.mark.parametrize("frm,to", _ILLEGAL, ids=[f"{a}->{b}" for a, b in _ILLEGAL])
def test_illegal_task_transitions_raise(frm: str, to: str) -> None:
    if frm == TaskState.COMPLETED.value:
        with pytest.raises(TaskCompletedImmutable):
            assert_transition(frm, to)
    else:
        with pytest.raises(IllegalTaskTransition):
            assert_transition(frm, to)


def test_event_catalog_names_are_canonical() -> None:
    assert TASK_SESSION_EVENT_TYPES == frozenset(
        {
            EVENT_TASK_ASSIGNED,
            EVENT_TASK_STARTED,
            EVENT_TASK_COMPLETED,
            EVENT_TASK_SKIPPED,
            EVENT_TASK_EXPIRED,
            EVENT_STUDY_SESSION_STARTED,
            EVENT_STUDY_SESSION_ENDED,
        }
    )


def test_legal_illegal_counts_cover_full_matrix() -> None:
    """Gate checklist: every ordered pair is either legal or illegal-covered."""
    n = len(_ALL_STATES)
    # exclude self-loops from illegal set (frm != to)
    assert len(_LEGAL) + len(_ILLEGAL) == n * (n - 1)


# --- happy path + skip confirmation -------------------------------------------


def test_planned_available_inprogress_completed_path() -> None:
    svc, student = _svc()
    task = svc.assign(
        student=student,
        task_type=TaskType.RECALL,
        knowledge_point_ids=[_ALG_L4],
        estimated_minutes=15,
        initial_state=TaskState.PLANNED,
        occurred_at=_T0,
    )
    assert task.state is TaskState.PLANNED
    task = svc.make_available(task.task_id, student=student, occurred_at=_T0 + timedelta(hours=1))
    assert task.state is TaskState.AVAILABLE
    task, session = svc.start(task.task_id, student=student, occurred_at=_T0 + timedelta(hours=2))
    assert task.state is TaskState.IN_PROGRESS
    assert session is not None and session.is_open
    graph = load_sz_junior_math_graph()
    mastery = bkt_initial(
        student_id=student.student_id,
        knowledge_point_id=_ALG_L4,
        graph=graph,
        updated_at=_T0,
    )
    before = mastery.p_know
    task, proposal, after = svc.complete(
        task.task_id,
        student=student,
        mastery_state=mastery,
        occurred_at=_T0 + timedelta(hours=3),
    )
    assert task.state is TaskState.COMPLETED
    assert proposal.source_event_id == task.last_event_id
    assert after is mastery
    assert after.p_know == before
    types = [e.event_type for e in svc.store.list_all()]
    assert EVENT_TASK_COMPLETED in types
    assert EVENT_STUDY_SESSION_STARTED in types


def test_skip_without_confirmation_does_not_land_terminal() -> None:
    svc, student = _svc()
    task = _assign_available(svc, student)
    with pytest.raises(SkipNotConfirmed):
        svc.skip(task.task_id, student=student, confirmed=False)
    still = svc.tasks.require(task.task_id)
    assert still.state is TaskState.AVAILABLE
    assert still.state.value not in {"Skipped", "Completed", "Expired"}
    assert not any(e.event_type == EVENT_TASK_SKIPPED for e in svc.store.list_all())


def test_skip_with_confirmation_from_available_and_inprogress() -> None:
    svc, student = _svc()
    a = _assign_available(svc, student)
    skipped = svc.skip(a.task_id, student=student, confirmed=True, mark_goal_at_risk=False)
    assert skipped.state is TaskState.SKIPPED
    assert skipped.skip_confirmed is True

    b = _assign_available(svc, student)
    b, _ = svc.start(b.task_id, student=student, open_session=False)
    skipped2 = svc.skip(b.task_id, student=student, confirmed=True, mark_goal_at_risk=False)
    assert skipped2.state is TaskState.SKIPPED


def test_expire_from_available_and_inprogress() -> None:
    svc, student = _svc()
    a = _assign_available(svc, student)
    assert svc.expire(a.task_id, student=student).state is TaskState.EXPIRED
    b = _assign_available(svc, student)
    b, _ = svc.start(b.task_id, student=student, open_session=False)
    assert svc.expire(b.task_id, student=student).state is TaskState.EXPIRED


# --- Completed never resurrects -----------------------------------------------


def test_completed_task_never_resurrects_invariant() -> None:
    svc, student = _svc()
    task = _assign_available(svc, student)
    task, _ = svc.start(task.task_id, student=student, open_session=False)
    done, _, _ = svc.complete(task.task_id, student=student)
    assert done.state is TaskState.COMPLETED

    with pytest.raises(TaskCompletedImmutable):
        svc.start(done.task_id, student=student, open_session=False)
    with pytest.raises(TaskCompletedImmutable):
        svc.skip(done.task_id, student=student, confirmed=True, mark_goal_at_risk=False)
    with pytest.raises(TaskCompletedImmutable):
        svc.expire(done.task_id, student=student)
    with pytest.raises(TaskCompletedImmutable):
        assert_transition(TaskState.COMPLETED.value, TaskState.AVAILABLE.value)

    fresh = svc.create_for_repractice(done.task_id, student=student)
    assert fresh.task_id != done.task_id
    assert svc.tasks.require(done.task_id).state is TaskState.COMPLETED
    assert fresh.state is TaskState.AVAILABLE


# --- TaskSkipped → TP-11 mark_at_risk only ------------------------------------


def test_task_skipped_calls_mark_at_risk_not_new_rules() -> None:
    svc, student = _svc(with_goal=True)
    assert svc.goal_service is not None
    gid = uuid4()
    goal = svc.goal_service.create(
        student=student,
        title="冲刺",
        success_criteria="apply on ALG-QUAD",
        domain_ids=("ALG",),
        subject_target_profiles=(
            SubjectTargetProfile(
                subject=Subject.MATHEMATICS.value,
                topic_targets=(
                    TopicTarget(
                        l2_id="ALG-QUAD",
                        target_bloom_level="apply",
                        target_l4_ids=(_ALG_L4,),
                    ),
                ),
            ),
        ),
        time_policy_ref="time-policy:placeholder-v1",
        goal_id=gid,
        objectives=(
            LearningObjective.create(
                goal_id=gid,
                knowledge_point_ids=[_ALG_L4],
                mastery_threshold=0.7,
            ),
        ),
        occurred_at=_T0,
    )
    goal = svc.goal_service.activate(goal.goal_id, student=student, occurred_at=_T0)
    assert goal.state is GoalState.ACTIVE

    task = svc.assign(
        student=student,
        task_type=TaskType.NEW,
        knowledge_point_ids=[_ALG_L4],
        estimated_minutes=20,
        initial_state=TaskState.AVAILABLE,
        goal_id=goal.goal_id,
        occurred_at=_T0,
    )
    svc.skip(task.task_id, student=student, confirmed=True, mark_goal_at_risk=True)
    at_risk = svc.goal_service.registry.require(goal.goal_id)
    assert at_risk.state is GoalState.AT_RISK
    assert any(e.event_type == "GoalMarkedAtRisk" for e in svc.store.list_all())
    assert any(e.event_type == EVENT_TASK_SKIPPED for e in svc.store.list_all())


# --- T-P3 property: TaskCompleted sequence never changes mastery --------------


def test_property_any_task_completed_sequence_leaves_mastery_unchanged() -> None:
    """Property: for any length of TaskCompleted emissions, BKT state is identical."""
    graph = load_sz_junior_math_graph()
    student = load_student_a()
    base = bkt_initial(
        student_id=student.student_id,
        knowledge_point_id=_ALG_L4,
        graph=graph,
        updated_at=_T0,
    )
    snap0 = take_snapshot(base)

    for n in range(0, 12):
        state = base
        svc, _ = _svc()
        for i in range(n):
            task = _assign_available(svc, student)
            task, _ = svc.start(
                task.task_id,
                student=student,
                open_session=False,
                occurred_at=_T0 + timedelta(minutes=i * 10),
            )
            _, _, state = svc.complete(
                task.task_id,
                student=student,
                mastery_state=state,
                occurred_at=_T0 + timedelta(minutes=i * 10 + 5),
            )
            state = on_task_completed(state)

        assert state is base or (
            state.p_know == base.p_know
            and state.observation_count == base.observation_count
        )
        assert state.p_know == snap0.p_know
        assert state.observation_count == snap0.observation_count
        for ev in svc.store.list_all():
            assert ev.event_type != "MasteryUpdated"
            if ev.event_type == EVENT_TASK_COMPLETED:
                assert ev.payload.get("mastery_touched") is False


def test_complete_only_yields_pending_evidence_proposal_not_mastery_write() -> None:
    svc, student = _svc()
    graph = load_sz_junior_math_graph()
    task = _assign_available(svc, student)
    task, _ = svc.start(task.task_id, student=student, open_session=False)
    done, proposal, _ = svc.complete(task.task_id, student=student)
    assert proposal.task_id == done.task_id
    assert proposal.knowledge_point_ids == (_ALG_L4,)
    pipe = EvidencePipeline(store=svc.store, graph=graph)
    proposed = pipe.propose(
        student_id=student.student_id,
        source_event_ids=[proposal.source_event_id],
        knowledge_point_ids=list(proposal.knowledge_point_ids),
        competency=proposal.suggested_competency,
        evidence_type="IndependentCorrect",
        confidence=0.9,
    )
    with pytest.raises(MasteryUpdateForbiddenError):
        apply_observation_from_evidence(evidence=proposed, graph=graph)


# --- Session: TimeOnTask weight 0 cannot drive FSRS/BKT -----------------------


def test_session_duration_time_on_task_cannot_drive_bkt_or_fsrs() -> None:
    svc, student = _svc()
    graph = load_sz_junior_math_graph()
    session = svc.start_session(student=student, occurred_at=_T0)
    closed, tot = svc.end_session(
        session.session_id,
        student=student,
        occurred_at=_T0 + timedelta(minutes=40),
    )
    assert closed.state.value == "Closed"
    assert tot["evidence_type"] == "TimeOnTask"
    assert tot["weight"] == 0.0
    assert tot["must_not_drive_mastery"] is True
    assert closed.duration_minutes == pytest.approx(40.0)

    end_event_id = closed.last_event_id
    pipe = EvidencePipeline(store=svc.store, graph=graph)
    proposed = pipe.propose(
        student_id=student.student_id,
        source_event_ids=[end_event_id],
        knowledge_point_ids=[_ALG_L4],
        competency="recall",
        evidence_type="TimeOnTask",
        confidence=1.0,
    )
    assert proposed.weight == 0.0
    committed = pipe.commit(proposed.evidence_id)

    with pytest.raises(MasteryServiceError, match="zero-weight|neutral|TimeOnTask"):
        apply_observation_from_evidence(evidence=committed, graph=graph)
    with pytest.raises(FsrsServiceError, match="zero-weight|TimeOnTask"):
        apply_review_from_evidence(evidence=committed, graph=graph)


def test_session_load_monitoring_emits_events_only() -> None:
    svc, student = _svc()
    session = svc.start_session(
        student=student,
        load_signals=[{"kind": "self_report", "load": 0.4}],
        occurred_at=_T0,
    )
    updated = svc.record_load_signal(
        session.session_id,
        student=student,
        signal={"kind": "hesitation", "ms": 1200},
        occurred_at=_T0 + timedelta(minutes=5),
    )
    assert len(updated.load_signals) == 2
    load_events = [
        e
        for e in svc.store.list_all()
        if e.event_type == EVENT_STUDY_SESSION_STARTED
        and e.payload.get("load_signal_only") is True
    ]
    assert len(load_events) == 1
    # No Attention Constraint / Drum events from this TP.
    assert not any("Attention" in e.event_type or "Constraint" in e.event_type for e in svc.store.list_all())  # noqa: E501
