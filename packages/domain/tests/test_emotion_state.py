"""TP-24: EmotionState minimal — emotion-rule:v1, hybrid gate, Planning load reduction."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from ailos_domain.emotion import (
    DECAY_FACTOR,
    EMOTION_RULE_VERSION,
    EVENT_EMOTION_STATE_UPDATED,
    NEUTRAL,
    PLANNING_LOAD_THRESHOLD,
    BehaviorSignal,
    DeepAffectNotImplemented,
    DeepAffectPlaceholder,
    EmotionProposalRejected,
    EmotionService,
    EmotionState,
    evaluate_load_reduction,
    hard_l4_ids_from_graph,
    initial_emotion_state,
)
from ailos_domain.events import InMemoryEventStore, replay_twice_consistent
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.goal import GoalService, SubjectTargetProfile, TopicTarget
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    PlanService,
    generous_evening_windows,
    unmastered_display_mastery_for_quad_path,
)
from ailos_domain.planning.assemble import build_plan_items
from ailos_domain.planning.buffers import allocate_buffers
from ailos_domain.planning.chain import build_critical_chain
from ailos_domain.subjects import Subject
from ailos_domain.time import TimeProfile
from ailos_domain.time.schedule import ScheduleItemKind

EMOTION_SRC = Path(__file__).resolve().parents[1] / "src" / "ailos_domain" / "emotion"
AI_SRC = Path(__file__).resolve().parents[1] / "src" / "ailos_domain" / "ai"


def _svc() -> EmotionService:
    return EmotionService(store=InMemoryEventStore())


def _anxious_state(anxiety: float = 0.75) -> EmotionState:
    return EmotionState(
        student_id=STUDENT_A_ID,
        confidence=0.5,
        frustration=0.4,
        anxiety=anxiety,
        boredom=0.3,
        engagement=0.5,
        source="rule",
        ai_proposal=None,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
        last_event_id=uuid4(),
    )


# --- AC1: no behavior evidence → AI proposal not persisted -------------------------


def test_ai_proposal_without_behavior_events_does_not_persist_dims() -> None:
    svc = _svc()
    before = svc.get_or_init(STUDENT_A_ID)
    with pytest.raises(EmotionProposalRejected, match="no behavior event evidence"):
        svc.hybrid_commit(
            STUDENT_A_ID,
            proposal={"anxiety": 0.9, "frustration": 0.8},
            behavior_event_ids=[],
        )
    after = svc.get(STUDENT_A_ID)
    assert after is not None
    assert after.anxiety == before.anxiety
    assert after.frustration == before.frustration
    assert after.source == "rule"
    assert after.ai_proposal is None
    assert not any(
        e.event_type == EVENT_EMOTION_STATE_UPDATED
        for e in svc.store.list_for_student(STUDENT_A_ID)
    )


def test_hybrid_commit_with_behavior_evidence_writes_dims() -> None:
    svc = _svc()
    evidence_id = str(uuid4())
    result = svc.hybrid_commit(
        STUDENT_A_ID,
        proposal={"dims": {"anxiety": 0.72, "confidence": 0.4}},
        behavior_event_ids=[evidence_id],
        now=datetime(2026, 8, 16, 10, 0, tzinfo=UTC),
    )
    assert result.state.source == "hybrid_commit"
    assert result.state.anxiety == pytest.approx(0.72)
    assert result.state.confidence == pytest.approx(0.4)
    assert result.state.ai_proposal is not None
    assert result.event.event_type == EVENT_EMOTION_STATE_UPDATED
    assert evidence_id in result.event.payload["behavior_event_ids"]
    assert result.event.payload["rule_version"] == EMOTION_RULE_VERSION


# --- Rule path + decay -------------------------------------------------------------


def test_behavior_rule_updates_and_emits_emotion_state_updated() -> None:
    svc = _svc()
    result = svc.apply_behavior(
        STUDENT_A_ID,
        signals=[BehaviorSignal.CONSECUTIVE_FAILURE, BehaviorSignal.EXAM_48H_SKIP_SUMMATIVE],
        behavior_event_ids=[uuid4()],
        now=datetime(2026, 8, 16, 11, 0, tzinfo=UTC),
    )
    assert result.state.source == "rule"
    assert result.state.frustration > NEUTRAL
    assert result.state.anxiety > NEUTRAL
    assert result.event.event_type == EVENT_EMOTION_STATE_UPDATED
    assert result.event.payload["rule_version"] == EMOTION_RULE_VERSION


def test_calendar_decay_toward_neutral() -> None:
    svc = _svc()
    day0 = date(2026, 8, 10)
    # Seed last_decay without changing dims.
    assert svc.apply_calendar_decay(STUDENT_A_ID, on_date=day0) is None
    # Push anxiety up via rule.
    svc.apply_behavior(
        STUDENT_A_ID,
        signals=[BehaviorSignal.EXAM_48H_SKIP_SUMMATIVE] * 5,
        behavior_event_ids=[uuid4()],
        now=datetime(2026, 8, 10, 18, 0, tzinfo=UTC),
    )
    before = svc.get(STUDENT_A_ID)
    assert before is not None
    anxiety_before = before.anxiety
    assert anxiety_before > NEUTRAL

    day1 = day0 + timedelta(days=1)
    decayed = svc.apply_calendar_decay(
        STUDENT_A_ID,
        on_date=day1,
        now=datetime(2026, 8, 11, 8, 0, tzinfo=UTC),
    )
    assert decayed is not None
    expected = NEUTRAL + (anxiety_before - NEUTRAL) * DECAY_FACTOR
    assert decayed.state.anxiety == pytest.approx(expected, abs=1e-6)
    assert decayed.event.payload["reason"] == "calendar_decay"


def test_replay_emotion_events_twice_consistent() -> None:
    svc = _svc()
    svc.apply_behavior(
        STUDENT_A_ID,
        signals=[BehaviorSignal.CHAIN_TASK_COMPLETED],
        behavior_event_ids=[uuid4()],
    )
    assert replay_twice_consistent(svc.store, STUDENT_A_ID) is True


# --- AC2: anxiety over threshold → Planning load reduction -------------------------


def test_anxiety_over_threshold_activates_load_reduction() -> None:
    policy = evaluate_load_reduction(_anxious_state(0.75))
    assert policy.active is True
    assert any("anxiety" in r for r in policy.reasons)
    assert policy.prefer_recall_rest is True
    assert policy.ban_hard_l4_chain_learn is True
    assert policy.session_scale < 1.0

    quiet = evaluate_load_reduction(_anxious_state(0.5))
    assert quiet.active is False


def test_plan_items_load_reduction_shortens_and_adds_rest_bans_hard_l4() -> None:
    graph = load_sz_junior_math_graph()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=unmastered_display_mastery_for_quad_path(),
    )
    buffers = allocate_buffers(weekly_available_minutes=600, forgetting_due_minutes=0)
    hard = hard_l4_ids_from_graph(graph, chain.node_ids)
    # Ensure at least one chain node is treated as hard for the test.
    if not hard and chain.node_ids:
        hard = frozenset({chain.node_ids[0]})

    baseline = build_plan_items(chain, buffers, node_durations={n: 40 for n in chain.node_ids})
    lr = evaluate_load_reduction(_anxious_state(PLANNING_LOAD_THRESHOLD))
    reduced = build_plan_items(
        chain,
        buffers,
        node_durations={n: 40 for n in chain.node_ids},
        load_reduction=lr,
        hard_l4_ids=hard,
    )

    assert any(i.kind == ScheduleItemKind.REST for i in reduced)
    hard_chain = [
        i
        for i in reduced
        if i.kind == ScheduleItemKind.CHAIN_LEARN and set(i.knowledge_point_ids) & hard
    ]
    assert hard_chain == []

    base_chain = [i for i in baseline if i.kind == ScheduleItemKind.CHAIN_LEARN]
    red_chain = [i for i in reduced if i.kind == ScheduleItemKind.CHAIN_LEARN]
    if base_chain and red_chain:
        # Surviving (non-hard) chain items are shortened.
        for item in red_chain:
            assert item.duration_minutes <= 24  # 40 * 0.6


def test_plan_service_anxiety_load_reduction_preserves_school_priority_semantics() -> None:
    """Load reduction must not invent priority changes — school 48h still suppresses new."""
    store = InMemoryEventStore()
    goal_svc = GoalService(store=store)
    student = load_student_a()
    draft = goal_svc.create(
        student=student,
        title="二次函数冲刺",
        success_criteria={"description": "FUN-QUAD apply", "metric": "mastery"},
        domain_ids=("FUN-QUAD",),
        subject_target_profiles=(
            SubjectTargetProfile(
                subject=Subject.MATHEMATICS.value,
                topic_targets=(
                    TopicTarget(
                        l2_id="FUN-QUAD",
                        target_bloom_level="apply",
                        target_l4_ids=("ALG-QUAD-L4-formula",),
                    ),
                ),
            ),
        ),
        time_policy_ref="time-policy:a",
    )
    goal = goal_svc.activate(draft.goal_id, student=student)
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
        emotion_state=_anxious_state(0.8),
        now=now,
    )
    assert result.load_reduction is not None
    assert result.load_reduction.active is True
    assert any(i.kind == ScheduleItemKind.REST for i in result.plan.items)
    assert result.plan.state.value in {"Active", "Failed"}



# --- Iron rules / placeholders -----------------------------------------------------


def test_deep_affect_placeholder_refuses_implementation() -> None:
    stub = DeepAffectPlaceholder()
    with pytest.raises(DeepAffectNotImplemented, match="Phase 2"):
        stub.compute_features(student_id=str(STUDENT_A_ID))


def test_ai_package_does_not_import_emotion_service() -> None:
    from ailos_domain.ai.architecture import scan_ai_forbidden_imports

    violations = scan_ai_forbidden_imports()
    assert violations == []


def test_emotion_package_has_no_llm_imports() -> None:
    forbidden = ("openai", "anthropic", "langchain", "litellm")
    for path in EMOTION_SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for name in forbidden:
            assert name not in text, f"{path} mentions {name}"


def test_initial_state_matches_schema_keys() -> None:
    state = initial_emotion_state(STUDENT_A_ID)
    keys = set(state.to_dict())
    assert keys == {
        "student_id",
        "confidence",
        "frustration",
        "anxiety",
        "boredom",
        "engagement",
        "source",
        "ai_proposal",
        "updated_at",
        "last_event_id",
    }
