"""TP-20: answer/mistake/session → emotion-rule auto-update (对账)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ailos_domain.assessment import (
    AssessmentItem,
    AssessmentPurpose,
    AssessmentService,
    ItemKind,
)
from ailos_domain.emotion import (
    EVENT_EMOTION_STATE_UPDATED,
    SOURCE_RULE,
    EmotionService,
)
from ailos_domain.events import InMemoryEventStore
from ailos_domain.evidence import EvidencePipeline
from ailos_domain.fixtures import load_student_a
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.learning import LearningService, TaskType
from ailos_domain.mistake import MistakeService
from ailos_domain.planning.models import (
    BufferAllocation,
    BufferColor,
    BufferKind,
    PlanBuffers,
    PlanItem,
)
from ailos_domain.planning.next_action import (
    project_next_action_decision,
    select_plan_item_for_next_action,
)
from ailos_domain.time.schedule import ScheduleItemKind

_ALG_L4 = "ALG-QUAD-L4-formula"
_T0 = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)


def _emotion_svc() -> EmotionService:
    return EmotionService(store=InMemoryEventStore())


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


def test_record_attempt_auto_updates_emotion_via_rules() -> None:
    """对账：作答事件后 emotion_state 经规则服务自动更新（无手工 Command）。"""
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    pipe = EvidencePipeline(store=store, graph=graph)
    emotion = _emotion_svc()
    student = load_student_a()
    before = emotion.get_or_init(student.student_id, at=_T0)
    assert before.frustration == 0.5

    assess = AssessmentService(store=store, evidence=pipe, emotion_service=emotion)
    created = assess.create(
        student=student,
        purpose=AssessmentPurpose.FORMATIVE,
        items=[_mc_item(item_id="a1"), _mc_item(item_id="a2", answer_key=("B",))],
        occurred_at=_T0,
    )
    assess.start(created.assessment_id, student=student, occurred_at=_T0)
    assess.record_attempt(
        created.assessment_id,
        student=student,
        item_id="a1",
        response="A",  # wrong
        hint_level=0,
    )
    after_one = emotion.get(student.student_id)
    assert after_one is not None
    assert after_one.frustration > before.frustration
    assert after_one.source == SOURCE_RULE

    assess.record_attempt(
        created.assessment_id,
        student=student,
        item_id="a2",
        response="A",  # wrong again
        hint_level=0,
    )
    after_two = emotion.get(student.student_id)
    assert after_two is not None
    assert after_two.frustration >= after_one.frustration

    emotion_events = [
        e
        for e in emotion.store.list_for_student(student.student_id)
        if e.event_type == EVENT_EMOTION_STATE_UPDATED
    ]
    assert len(emotion_events) >= 1
    # 对账：registry 与最近 EmotionStateUpdated payload dims 一致
    last = emotion_events[-1]
    dims = last.payload["dims"]
    assert abs(float(dims["frustration"]) - after_two.frustration) < 1e-6


def test_mistake_create_and_session_end_auto_trigger_emotion() -> None:
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    emotion = _emotion_svc()
    student = load_student_a()
    base = emotion.get_or_init(student.student_id, at=_T0)

    mistakes = MistakeService(store=store, graph=graph, emotion_service=emotion)
    mistakes.create(student=student, occurred_at=_T0)
    after_mistake = emotion.get(student.student_id)
    assert after_mistake is not None
    assert after_mistake.frustration > base.frustration

    learning = LearningService(store=store, emotion_service=emotion)
    task = learning.assign(
        student=student,
        task_type=TaskType.NEW,
        knowledge_point_ids=(_ALG_L4,),
        estimated_minutes=20,
        occurred_at=_T0,
    )
    learning.make_available(task.task_id, student=student, occurred_at=_T0)
    learning.start(task.task_id, student=student, occurred_at=_T0)
    session = learning.start_session(student=student, task_id=task.task_id, occurred_at=_T0)
    learning.end_session(
        session.session_id,
        student=student,
        occurred_at=_T0 + timedelta(minutes=1),  # ultra-short
    )
    after_session = emotion.get(student.student_id)
    assert after_session is not None
    assert after_session.boredom > after_mistake.boredom

    learning.complete(task.task_id, student=student, occurred_at=_T0 + timedelta(minutes=2))
    after_complete = emotion.get(student.student_id)
    assert after_complete is not None
    assert after_complete.engagement > after_session.engagement


def test_red_buffer_next_action_skips_unrelated_chain_learn() -> None:
    """AC: 红缓冲不推无关新课。"""
    red_buffers = PlanBuffers(
        review=BufferAllocation(kind=BufferKind.REVIEW, allocated_minutes=10),
        forgetting=BufferAllocation(
            kind=BufferKind.FORGETTING,
            allocated_minutes=20,
            color=BufferColor.RED,
            consumption_ratio=0.8,
            planned_mastery=0.75,
            actual_mastery=0.4,
        ),
        schedule=BufferAllocation(kind=BufferKind.SCHEDULE, allocated_minutes=10),
        exam=BufferAllocation(kind=BufferKind.EXAM, allocated_minutes=0),
    )
    items = (
        PlanItem(
            item_id="chain:ALG-QUAD-L4-word:0",
            kind=ScheduleItemKind.CHAIN_LEARN,
            duration_minutes=30,
            knowledge_point_ids=("ALG-QUAD-L4-word",),
            label="unrelated new",
        ),
        PlanItem(
            item_id="recall:ALG-QUAD-L4-disc:0",
            kind=ScheduleItemKind.RECALL,
            duration_minutes=15,
            knowledge_point_ids=("ALG-QUAD-L4-disc",),
            label="due recall",
        ),
    )
    # When ChainLearn is first but red, skip to Recall
    chosen = select_plan_item_for_next_action(items, buffers=red_buffers)
    assert chosen is not None
    assert chosen.kind == ScheduleItemKind.RECALL
    decision = project_next_action_decision(items, buffers=red_buffers)
    assert decision is not None
    assert decision["type"] == "Recall"
    assert "红缓冲" in decision["rationale"]
