"""TP-15: Assessment state machine, scaffold Evidence rules, summative→Achieved link."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fsrs import Rating

from ailos_domain.assessment import (
    ASSESSMENT_EVENT_TYPES,
    CARELESS_RULE_VERSION,
    EVENT_ASSESSMENT_COMPLETED,
    EVENT_ASSESSMENT_STARTED,
    EVENT_ASSESSMENT_SUBMITTED,
    AssessmentItem,
    AssessmentPurpose,
    AssessmentService,
    AssessmentState,
    IllegalAssessmentTransition,
    ItemKind,
    allowed_transitions,
    assert_transition,
    classify_evidence_type,
    default_allowed_scaffold,
)
from ailos_domain.events import InMemoryEventStore
from ailos_domain.evidence import EvidencePipeline, EvidenceStatus
from ailos_domain.fixtures import load_student_a
from ailos_domain.forgetting.service import rating_from_evidence_type
from ailos_domain.goal import (
    GoalService,
    LearningObjective,
    SubjectTargetProfile,
    TopicTarget,
    evaluate_achieved,
    is_summative_evidence,
)
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.subjects import Subject

_ALG_L4 = "ALG-QUAD-L4-formula"
_T0 = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)


def _store_pipe():
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    pipe = EvidencePipeline(store=store, graph=graph)
    return store, pipe


def _svc() -> tuple[AssessmentService, object]:
    store, pipe = _store_pipe()
    return AssessmentService(store=store, evidence=pipe), load_student_a()


def _mc_item(**kw) -> AssessmentItem:
    defaults = dict(
        item_id="q1",
        kind=ItemKind.MULTIPLE_CHOICE,
        knowledge_point_ids=(_ALG_L4,),
        competency="apply",
        answer_key=("B",),
        option_meta={"A": {"slip": False}, "B": {}, "C": {"slip": True}},
    )
    defaults.update(kw)
    return AssessmentItem(**defaults)


def _fill_item(**kw) -> AssessmentItem:
    defaults = dict(
        item_id="q2",
        kind=ItemKind.FILL_BLANK,
        knowledge_point_ids=(_ALG_L4,),
        competency="apply",
        answer_key=("x=2",),
    )
    defaults.update(kw)
    return AssessmentItem(**defaults)


# --- STATE_MACHINES §3 table-driven -------------------------------------------

_ALL_STATES = tuple(s.value for s in AssessmentState)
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
def test_legal_assessment_transitions(frm: str, to: str) -> None:
    assert_transition(frm, to)


@pytest.mark.parametrize("frm,to", _ILLEGAL, ids=[f"{a}->{b}" for a, b in _ILLEGAL])
def test_illegal_assessment_transitions_raise(frm: str, to: str) -> None:
    with pytest.raises(IllegalAssessmentTransition):
        assert_transition(frm, to)


def test_legal_illegal_cover_full_matrix() -> None:
    n = len(_ALL_STATES)
    assert len(_LEGAL) + len(_ILLEGAL) == n * (n - 1)


def test_event_catalog_names_are_canonical() -> None:
    assert ASSESSMENT_EVENT_TYPES == frozenset(
        {
            EVENT_ASSESSMENT_STARTED,
            EVENT_ASSESSMENT_SUBMITTED,
            EVENT_ASSESSMENT_COMPLETED,
        }
    )
    # Forbidden invented names must not appear in catalog.
    assert "AssessmentExpired" not in ASSESSMENT_EVENT_TYPES
    assert "AssessmentDisputed" not in ASSESSMENT_EVENT_TYPES


# --- Scaffold AC (Blueprint §3.3) ---------------------------------------------


def test_hint_level_ge_1_correct_is_scaffolded_correct() -> None:
    """AC: 有提示 → ScaffoldedCorrect; IndependentCorrect 不可得."""
    item = _mc_item()
    assert (
        classify_evidence_type(is_correct=True, hint_level=1, item=item, response="B")
        == "ScaffoldedCorrect"
    )
    assert (
        classify_evidence_type(is_correct=True, hint_level=3, item=item, response="B")
        == "ScaffoldedCorrect"
    )
    assert (
        classify_evidence_type(is_correct=True, hint_level=0, item=item, response="B")
        == "IndependentCorrect"
    )


def test_service_scaffold_path_emits_scaffolded_correct_evidence() -> None:
    svc, student = _svc()
    a = svc.create(
        student=student,
        purpose=AssessmentPurpose.FORMATIVE,
        items=[_mc_item()],
        occurred_at=_T0,
    )
    assert a.allowed_scaffold == 3
    svc.start(a.assessment_id, student=student, occurred_at=_T0)
    _, graded = svc.record_attempt(
        a.assessment_id,
        student=student,
        item_id="q1",
        response="B",
        hint_level=2,
    )
    assert graded.evidence_type == "ScaffoldedCorrect"
    assert graded.validity["assessment_purpose"] == "formative"
    svc.submit(a.assessment_id, student=student)
    done, evidences = svc.evaluate(a.assessment_id, student=student)
    assert done.state is AssessmentState.EVALUATED
    assert len(evidences) == 1
    assert evidences[0].type == "ScaffoldedCorrect"
    assert evidences[0].status == EvidenceStatus.COMMITTED.value
    assert evidences[0].validity["assessment_purpose"] == "formative"
    assert evidences[0].validity["hint_level"] == 2


# --- CarelessError rule (careless:v1) -----------------------------------------


def test_careless_slip_distractor_and_transcription() -> None:
    mc = _mc_item()
    assert (
        classify_evidence_type(is_correct=False, hint_level=0, item=mc, response="C")
        == "CarelessError"
    )
    assert (
        classify_evidence_type(is_correct=False, hint_level=0, item=mc, response="A")
        == "Failure"
    )
    fill = _fill_item()
    assert (
        classify_evidence_type(is_correct=False, hint_level=0, item=fill, response="x=3")
        == "CarelessError"
    )  # Levenshtein(x=2, x=3)=1
    assert (
        classify_evidence_type(
            is_correct=False, hint_level=0, item=fill, response="totally-wrong"
        )
        == "Failure"
    )
    assert CARELESS_RULE_VERSION == "careless:v1"


# --- Summative scaffold policy + Achieved linkage -----------------------------


def test_summative_default_scaffold_zero_and_violation_recorded() -> None:
    assert default_allowed_scaffold(AssessmentPurpose.SUMMATIVE) == 0
    svc, student = _svc()
    a = svc.create(
        student=student,
        purpose=AssessmentPurpose.SUMMATIVE,
        items=[_mc_item()],
        occurred_at=_T0,
    )
    assert a.allowed_scaffold == 0
    svc.start(a.assessment_id, student=student)
    _, graded = svc.record_attempt(
        a.assessment_id,
        student=student,
        item_id="q1",
        response="B",
        hint_level=1,
    )
    assert graded.evidence_type == "ScaffoldedCorrect"
    assert graded.attempt.scaffold_violation is True
    assert graded.attempt.attempt_weight_factor == 0.5
    assert graded.validity["scaffold_violation"] is True
    assert graded.validity["assessment_purpose"] == "summative"


@dataclass(frozen=True, slots=True)
class _MasteryStub:
    p_know: float
    display_mastery: float


def test_summative_independent_evidence_accepted_by_is_summative_and_achieved() -> None:
    """TP-11 linkage: validity.assessment_purpose=summative → Achieved path."""
    svc, student = _svc()
    a = svc.create(
        student=student,
        purpose=AssessmentPurpose.SUMMATIVE,
        items=[_mc_item()],
        occurred_at=_T0,
    )
    svc.start(a.assessment_id, student=student)
    svc.record_attempt(
        a.assessment_id,
        student=student,
        item_id="q1",
        response="B",
        hint_level=0,
    )
    svc.submit(a.assessment_id, student=student)
    done, evidences = svc.evaluate(a.assessment_id, student=student)
    ev = evidences[0]
    assert ev.type == "IndependentCorrect"
    assert ev.validity["assessment_purpose"] == "summative"
    assert is_summative_evidence(ev) is True

    # Formative-tagged IndependentCorrect must NOT count as summative.
    pipe2 = EvidencePipeline(store=svc.store, graph=load_sz_junior_math_graph())
    form = pipe2.propose(
        student_id=student.student_id,
        source_event_ids=[done.last_event_id],
        knowledge_point_ids=[_ALG_L4],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.9,
        validity={"assessment_purpose": "formative", "independent": True},
    )
    form = pipe2.commit(form.evidence_id)
    assert is_summative_evidence(form) is False

    gid = uuid4()
    goal_svc = GoalService(store=svc.store)
    goal = goal_svc.create(
        student=student,
        title="冲刺总结性",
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
    goal_svc.activate(goal.goal_id, student=student, occurred_at=_T0)
    evaluation = evaluate_achieved(
        goal_svc.registry.require(gid),
        committed_evidence=[ev],
        mastery_by_kp={_ALG_L4: _MasteryStub(p_know=0.85, display_mastery=0.82)},
    )
    assert evaluation.may_achieve is True
    assert "criteria_met" in evaluation.reasons


# --- Hybrid open + Disputed path ----------------------------------------------


def test_open_item_hybrid_stays_proposed_until_rule_commit() -> None:
    svc, student = _svc()
    open_item = AssessmentItem(
        item_id="q_open",
        kind=ItemKind.OPEN,
        knowledge_point_ids=(_ALG_L4,),
        competency="apply",
        answer_key=(),
    )
    a = svc.create(
        student=student,
        purpose=AssessmentPurpose.FORMATIVE,
        items=[open_item],
        occurred_at=_T0,
    )
    svc.start(a.assessment_id, student=student)
    _, graded = svc.record_attempt(
        a.assessment_id,
        student=student,
        item_id="q_open",
        response="because discriminant...",
        hint_level=0,
        hybrid_proposed_correct=True,
    )
    assert graded.attempt.grading_mode == "hybrid_proposed"
    assert graded.evidence_type == "IndependentCorrect"
    svc.submit(a.assessment_id, student=student)
    disputed = svc.dispute(a.assessment_id, student=student, reason="ai score review")
    assert disputed.state is AssessmentState.DISPUTED
    done, evidences = svc.evaluate(a.assessment_id, student=student)
    assert done.state is AssessmentState.EVALUATED
    assert evidences[0].status == EvidenceStatus.PROPOSED.value

    # DETERMINISTIC_AI_BOUNDARY §1.3: commit authority = rule service.
    committed = svc.commit_hybrid_attempt(
        done.assessment_id,
        student=student,
        attempt_id=graded.attempt.attempt_id,
    )
    assert committed.status == EvidenceStatus.COMMITTED.value
    assert committed.validity["assessment_purpose"] == "formative"

    # EvidenceDisputed freezes committed Hybrid evidence for re-review (§5).
    frozen = svc.dispute_evidence(committed.evidence_id, reason="needs human regrade")
    assert frozen.status == EvidenceStatus.DISPUTED.value
    assert any(e.event_type == "EvidenceDisputed" for e in svc.store.list_all())


def test_happy_path_events_and_expire() -> None:
    svc, student = _svc()
    a = svc.create(
        student=student,
        purpose=AssessmentPurpose.DIAGNOSTIC,
        items=[_fill_item()],
        occurred_at=_T0,
    )
    assert a.state is AssessmentState.CREATED
    started = svc.start(a.assessment_id, student=student)
    assert started.state is AssessmentState.STARTED
    expired = svc.expire(a.assessment_id, student=student)
    assert expired.state is AssessmentState.EXPIRED
    types = {e.event_type for e in svc.store.list_all()}
    assert EVENT_ASSESSMENT_STARTED in types
    assert "AssessmentExpired" not in types


# --- FSRS rating map (TP-15 refinement) ---------------------------------------

# Old (TP-08) → New (TP-15) complete对照 for gate report.
_FSRS_RATING_MAP_TP15 = {
    "Failure": Rating.Again,  # unchanged
    "CarelessError": Rating.Hard,  # unchanged
    "ScaffoldedCorrect": Rating.Hard,  # unchanged
    "IndependentCorrect": Rating.Good,  # unchanged
    "SpacedCorrect": Rating.Easy,  # was Good
    "TransferCorrect": Rating.Easy,  # was Good
    "VariantCorrect": Rating.Good,  # unchanged
    "ExplanationAdequate": Rating.Hard,  # was Good
    "ApplicationSuccess": Rating.Easy,  # unchanged
}


@pytest.mark.parametrize("etype,rating", sorted(_FSRS_RATING_MAP_TP15.items()))
def test_fsrs_evidence_type_rating_map_tp15(etype: str, rating: Rating) -> None:
    assert rating_from_evidence_type(etype) is rating
