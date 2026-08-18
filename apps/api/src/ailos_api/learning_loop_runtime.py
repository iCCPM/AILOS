"""TP-41 student learning loop — orchestrate existing domain services only.

Reuses TP-11 Goal, TP-15 Assessment, TP-07 Evidence, TP-08/09 FSRS+BKT,
TP-13 Planning, TP-16 Constraint, TP-17 Mistake. No parallel formulas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.assessment import (
    AssessmentItem,
    AssessmentPurpose,
    AssessmentService,
    AssessmentState,
    ItemKind,
)
from ailos_domain.content import ItemSelector, seed_phase1_published_questions
from ailos_domain.constraint import ConstraintEngine
from ailos_domain.constraint.inputs import ConstraintTwinInput, ForgettingSignal
from ailos_domain.evidence import EvidencePipeline, EvidenceStatus
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.forgetting.service import apply_review_from_evidence
from ailos_domain.goal import (
    EVENT_GOAL_ACTIVATED,
    EVENT_GOAL_CREATED,
    GoalService,
    GoalState,
    SubjectTargetProfile,
    TopicTarget,
)
from ailos_domain.goal.models import LearningGoal
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.knowledge.grain import resolve_attachment_grain
from ailos_domain.mastery.blend import display_mastery as blend_display
from ailos_domain.mastery.models import BktSkillState, DEFAULT_BKT_PARAMS
from ailos_domain.mastery.read_model import read_view_from_snapshot
from ailos_domain.mastery.service import apply_observation_from_evidence, initial_state
from ailos_domain.mastery.snapshot import take_snapshot
from ailos_domain.mistake.models import MistakeState
from ailos_domain.forgetting.models import (
    ALGORITHM_FSRS,
    DEFAULT_FSRS_COMPETENCY,
    FsrsCardKey,
    FsrsMemoryState,
)
from ailos_domain.planning import PlanService, generous_evening_windows
from ailos_domain.planning.buffers import requires_replanning
from ailos_domain.planning.errors import PlanValidationError
from ailos_domain.planning.chain import EmptyCriticalChainError
from ailos_domain.planning.next_action import (
    buffer_summaries_for_twin,
    project_next_action_decision,
)
from ailos_domain.planning.school_priority import evaluate_school_priority
from ailos_domain.student import Student
from ailos_domain.subjects import Subject
from ailos_domain.time.profile import TimeProfile

from ailos_api.content_runtime import get_content_engine
from ailos_api.emotion_runtime import get_emotion_service
from ailos_api.event_store import get_event_store
from ailos_api.mistake_runtime import get_mistake_runtime
from ailos_api.school_runtime import get_school_runtime

TRIAL_L4 = "ALG-QUAD-L4-vieta"
TRIAL_L2 = "ALG-QUAD"
TIME_POLICY_REF = "time-policy:a"
TWIN_VERSION = "twin:v1"
EVENT_MASTERY_UPDATED = "MasteryUpdated"
PRODUCER_MASTERY = "mastery.bkt_fsrs"


def _iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _parse_dt(raw: Any) -> datetime | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=UTC)
    text = str(raw).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class LearningLoopRuntime:
    """In-process student loop. State rebuilds from the event log on restart."""

    store: EventStore = field(default_factory=get_event_store)
    _now: datetime | None = None
    started_plan_item_ids: list[str] = field(default_factory=list)
    current_attempt: dict[str, Any] | None = None
    last_feedback: dict[str, Any] | None = None
    last_adaptation_audit: str = "none"
    last_plan_payload: dict[str, Any] | None = None
    last_constraint_event_id: str | None = None
    bkt: dict[str, BktSkillState] = field(default_factory=dict)
    fsrs: dict[str, FsrsMemoryState] = field(default_factory=dict)
    submissions: dict[str, dict[str, Any]] = field(default_factory=dict)
    _graph: Any = field(default=None, repr=False)
    goal_service: GoalService = field(init=False)
    evidence: EvidencePipeline = field(init=False)
    assessment: AssessmentService = field(init=False)
    plans: PlanService = field(init=False)
    constraints: ConstraintEngine = field(init=False)

    def __post_init__(self) -> None:
        self._graph = load_sz_junior_math_graph()
        self.goal_service = GoalService(store=self.store)
        self.evidence = EvidencePipeline(store=self.store, graph=self._graph)
        self.assessment = AssessmentService(
            store=self.store,
            evidence=self.evidence,
            emotion_service=get_emotion_service(),
        )
        self.plans = PlanService(store=self.store, goal_service=self.goal_service)
        self.constraints = ConstraintEngine(store=self.store)
        engine = get_content_engine()
        seed_phase1_published_questions(engine.store)

    def now(self) -> datetime:
        return self._now or _utc_now()

    def set_clock(self, at: datetime | None) -> None:
        self._now = at

    def student(self) -> Student:
        student = load_student_a()
        if student.get_time_profile(TIME_POLICY_REF) is None:
            student.attach_time_profile(
                TimeProfile(time_policy_id=TIME_POLICY_REF, student_id=student.student_id)
            )
        return student

    def active_goal(self) -> LearningGoal | None:
        live = [
            g
            for g in self.goal_service.registry.all()
            if g.student_id == STUDENT_A_ID and g.state == GoalState.ACTIVE
        ]
        return live[-1] if live else None

    def _l4_ids(self, kp_ids: list[str] | tuple[str, ...]) -> list[str]:
        out: list[str] = []
        for kid in kp_ids:
            node = self._graph.get_node(kid)
            if node is None:
                continue
            if int(node.level) == 4:
                out.append(kid)
        return out or list(kp_ids)

    def _grain_for(self, kp_id: str) -> str:
        return resolve_attachment_grain(self._graph, kp_id)

    def display_mastery_map(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for kp, state in self.bkt.items():
            card = self.fsrs.get(kp)
            retr = float(card.retrievability) if card is not None else 0.0
            out[kp] = blend_display(
                p_know=state.p_know,
                retrievability=retr,
                transfer_readiness=state.transfer_readiness,
            )
        return out

    def mastery_states(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for kp, state in sorted(self.bkt.items()):
            card = self.fsrs.get(kp)
            snap = take_snapshot(
                state,
                taken_at=state.updated_at,
                retrievability=float(card.retrievability) if card else 0.0,
                stability_days=float(card.stability_days) if card else None,
                difficulty=float(card.difficulty) if card else None,
                fsrs_due_at=card.fsrs_due_at if card else None,
                last_rating=card.last_rating if card else None,
            )
            rows.append(read_view_from_snapshot(snap).to_contract_dict())
        return rows

    def _twin_input(self, student: Student, goal: LearningGoal | None) -> ConstraintTwinInput:
        clock = self.now()
        forgetting: list[ForgettingSignal] = []
        red: set[str] = set()
        for card in self.fsrs.values():
            due = bool(card.fsrs_due_at and card.fsrs_due_at <= clock)
            forgetting.append(
                ForgettingSignal(
                    knowledge_point_id=card.key.knowledge_point_id,
                    retrievability=float(card.retrievability),
                    due=due,
                    fsrs_due_at=card.fsrs_due_at,
                )
            )
            if due and float(card.retrievability) < 0.4:
                red.add(card.key.knowledge_point_id)
        return ConstraintTwinInput(
            student_id=student.student_id,
            twin_version=TWIN_VERSION,
            as_of=clock,
            goal_id=goal.goal_id if goal else None,
            goal_domain_ids=tuple(goal.domain_ids) if goal else (),
            display_mastery=self.display_mastery_map(),
            forgetting=tuple(forgetting),
            forgetting_red_ids=frozenset(red),
            available_minutes=float(
                sum(w.duration_minutes for w in generous_evening_windows(start=clock))
            ),
        )

    def _identify(self, student: Student, goal: LearningGoal | None) -> Any:
        identified = self.constraints.identify(
            self._twin_input(student, goal), graph=self._graph
        )
        self.last_constraint_event_id = str(identified.event.event_id)
        return identified

    def _ensure_plan(self, student: Student, goal: LearningGoal, *, adapt: bool) -> str:
        clock = self.now()
        identified = self._identify(student, goal)
        snap = identified.snapshot
        drum = next((c for c in snap.instances if c.is_drum), None)
        windows = generous_evening_windows(start=clock)
        school = get_school_runtime().school_occupancies(student.student_id)
        previous = self.plans.registry.active_for_goal(goal.goal_id)
        need_adapt = adapt and previous is not None
        no_adapt_needed = False
        if need_adapt:
            no_adapt_needed = not requires_replanning(previous.buffers) and (
                previous.drum_id == snap.drum_constraint_id
            )
        if no_adapt_needed:
            self.last_adaptation_audit = "no_adaptation:buffers_ok_drum_unchanged"
            return self.last_adaptation_audit
        try:
            result = self.plans.generate_plan(
                goal=goal,
                student=student,
                graph=self._graph,
                time_profile=student.require_time_profile(TIME_POLICY_REF),
                available_windows=windows,
                display_mastery=self.display_mastery_map(),
                school_occupancy=school,
                fsrs_states=tuple(self.fsrs.values()),
                drum_id=snap.drum_constraint_id,
                drum_target_id=drum.target_ref if drum else None,
                twin_version=TWIN_VERSION,
                forgetting_red_ids=self._twin_input(student, goal).forgetting_red_ids,
                now=clock,
                adapt_from=previous if need_adapt else None,
                emotion_state=get_emotion_service().get_or_init(
                    student.student_id, at=clock
                ),
            )
        except (PlanValidationError, EmptyCriticalChainError) as exc:
            self.last_adaptation_audit = f"no_adaptation:plan_blocked:{exc}"
            return self.last_adaptation_audit
        self.last_adaptation_audit = (
            "plan_adapted" if need_adapt else "plan_generated"
        )
        self.last_plan_payload = {
            "plan_id": str(result.plan.plan_id),
            "goal_id": str(goal.goal_id),
            "version": result.plan.version,
            "state": result.plan.state.value,
            "item_ids": [i.item_id for i in result.plan.items],
            "critical_chain": list(result.plan.critical_chain.node_ids),
            "requires_replanning": requires_replanning(result.plan.buffers),
        }
        return self.last_adaptation_audit

    def project(self) -> dict[str, Any]:
        student = self.student()
        goal = self.active_goal()
        clock = self.now()
        snap = self.constraints.registry.get(student.student_id)
        skip_identify = snap is None and (
            self.last_plan_payload is not None or self.last_constraint_event_id is not None
        )
        if snap is None and not skip_identify:
            snap = self._identify(student, goal).snapshot
        drum = (
            next((c for c in snap.instances if c.is_drum), None) if snap is not None else None
        )
        plan = (
            self.plans.registry.active_for_goal(goal.goal_id) if goal is not None else None
        )
        school = evaluate_school_priority(
            get_school_runtime().school_occupancies(student.student_id), now=clock
        )
        buffers = plan.buffers if plan is not None else None
        items = plan.items if plan is not None else ()
        if plan is None and goal is None:
            hint = snap.next_action if snap is not None else None
            decision = project_next_action_decision(
                (), buffers=None, drum=drum, hint=hint
            )
        elif plan is None and self.last_plan_payload:
            chain = list(self.last_plan_payload.get("critical_chain") or [])
            first = str(chain[0]) if chain else TRIAL_L4
            decision = {
                "type": "New",
                "knowledge_point_ids": [first],
                "estimated_minutes": 30,
                "plan_item_id": f"chain:{first}:0",
                "title": f"接着学「{first}」",
                "rationale": "按 CCPM 计划执行",
            }
        else:
            decision = project_next_action_decision(
                items,
                buffers=buffers,
                drum=drum,
                hint=snap.next_action if snap is not None else None,
                suppress_new_on_red=True,
            )
            if school.suppress_unrelated_new_lessons and decision and decision.get("type") == "New":
                decision = project_next_action_decision(
                    items,
                    buffers=buffers,
                    drum=drum,
                    hint=snap.next_action if snap is not None else None,
                    suppress_new_on_red=True,
                )
        if school.homework_due_or_imminent and (
            decision is None or decision.get("type") == "New"
        ):
            hw = school.nearest_homework
            decision = {
                "type": "Homework",
                "knowledge_point_ids": [],
                "estimated_minutes": 30,
                "plan_item_id": hw.occupancy_id if hw else "school:homework",
                "title": "先完成校内作业",
                "rationale": "学校作业优先于系统新课",
            }
        emotion = get_emotion_service().get_or_init(student.student_id, at=clock)
        twin_state = {
            "twin_version": TWIN_VERSION,
            "student_id": str(student.student_id),
            "goal_id": str(goal.goal_id) if goal else None,
            "drum_constraint_id": snap.drum_constraint_id if snap is not None else None,
            "taken_at": _iso(clock),
            "payload": {
                "constraint": drum.to_dict() if drum else None,
                "buffers": buffer_summaries_for_twin(buffers) if buffers else [],
                "decision": decision,
            },
            "rebuilt_from_event_id": self.last_constraint_event_id
            or (str(snap.drum_constraint_id) if snap and snap.drum_constraint_id else ""),
        }
        extras = {
            "daily_quotes": [
                {"id": "q1", "text": "今天不用一次爬完山，走稳这一小步就很好。"},
                {"id": "q2", "text": "记混了也没关系，我们一起把容易混的地方慢慢分清。"},
                {"id": "q3", "text": "休息一下也是学习的一部分，回来我们接着。"},
            ],
            "task_progress": {
                "completed": len(self.submissions),
                "total": max(len(items), len(self.submissions), 1 if goal else 0),
                "disclaimer_zh": "这是今日任务的完成情况，不是掌握程度。",
            },
            "weekly_summary": {
                "newly_lit_skills": len(self.bkt),
                "mistakes_closed": sum(
                    1
                    for m in get_mistake_runtime().service.registry.all()
                    if m.state == MistakeState.RESOLVED
                ),
                "next_week_direction_zh": "先把当前目标上的技能单元走通，再谈扩面。",
            },
        }
        active = None
        if goal is not None:
            active = {
                "goal_id": str(goal.goal_id),
                "state": goal.state.value,
                "title": goal.title,
                "domain_ids": list(goal.domain_ids),
            }
        return {
            "student": student,
            "twin_state": twin_state,
            "emotion_state": emotion.to_dict(),
            "next_action": decision,
            "today_extras": extras,
            "active_goal": active,
            "current_attempt": self.current_attempt,
            "last_feedback": self.last_feedback,
            "buffers": buffers,
            "items": items,
            "drum": drum,
            "school": school,
        }

    def event_types(self) -> list[str]:
        return [e.event_type for e in self.store.list_all()]

    def loop_query(self) -> dict[str, Any]:
        proj = self.project()
        return {
            "active_goal": proj["active_goal"],
            "current_attempt": proj["current_attempt"],
            "last_feedback": proj["last_feedback"],
            "next_action": proj["next_action"],
            "mastery_states": self.mastery_states(),
            "event_types": self.event_types(),
            "adaptation_audit": self.last_adaptation_audit,
            "plan": self.last_plan_payload,
        }

    def create_and_activate_goal(
        self,
        *,
        student_id: UUID,
        title: str | None = None,
        domain_ids: list[str] | None = None,
        success_criteria: Any = None,
    ) -> dict[str, Any]:
        student = self.student()
        if student.student_id != student_id:
            raise ValueError("Phase 1 only student A")
        existing = self.active_goal()
        if existing is not None:
            return {
                "goal_id": str(existing.goal_id),
                "state": existing.state.value,
                "idempotent": True,
                "mastery_touched": False,
            }
        domains = tuple(domain_ids or (TRIAL_L4,))
        profiles = (
            SubjectTargetProfile(
                subject=Subject.MATHEMATICS.value,
                topic_targets=(
                    TopicTarget(
                        l2_id=TRIAL_L2,
                        target_bloom_level="apply",
                        target_l4_ids=(TRIAL_L4,),
                    ),
                ),
            ),
        )
        draft = self.goal_service.create(
            student=student,
            title=title or "深圳中考数学",
            success_criteria=success_criteria
            or {"description": "一元二次方程根与系数关系达到应用层级"},
            domain_ids=domains,
            subject_target_profiles=profiles,
            time_policy_ref=TIME_POLICY_REF,
            occurred_at=self.now(),
        )
        goal = self.goal_service.activate(
            draft.goal_id, student=student, occurred_at=self.now()
        )
        self._ensure_plan(student, goal, adapt=False)
        return {
            "goal_id": str(goal.goal_id),
            "state": goal.state.value,
            "title": goal.title,
            "domain_ids": list(goal.domain_ids),
            "mastery_touched": False,
            "adaptation_audit": self.last_adaptation_audit,
        }

    def _select_objective(self, kps: list[str]):
        selector = ItemSelector(get_content_engine().store)
        excluded: list = []
        while True:
            question = selector.select(
                knowledge_point_ids=kps, competency=None, exclude_question_ids=excluded
            )
            if question is None:
                return None
            kind_raw = str((question.spec or {}).get("kind") or "multiple_choice")
            if kind_raw in {"mc", "multiple_choice", "fill", "fill_blank"}:
                return question
            excluded.append(question.id)

    def start_next_action(
        self, *, student_id: UUID, plan_item_id: str | None
    ) -> dict[str, Any]:
        student = self.student()
        if student.student_id != student_id:
            raise ValueError("Phase 1 only student A")
        proj = self.project()
        decision = proj["next_action"]
        if decision is None or decision.get("type") in {"set_goal"}:
            raise ValueError("no Active Goal — CreateAndActivateGoal first")
        if decision.get("type") == "Homework":
            chosen = plan_item_id or decision.get("plan_item_id")
            return {
                "started": True,
                "plan_item_id": chosen,
                "next_action": decision,
                "current_attempt": None,
                "mastery_touched": False,
                "started_count": len(self.started_plan_item_ids),
                "school_homework": True,
            }
        chosen = plan_item_id or decision.get("plan_item_id")
        if chosen:
            self.started_plan_item_ids.append(str(chosen))
        if self.current_attempt and self.current_attempt.get("plan_item_id") == chosen:
            return {
                "started": True,
                "plan_item_id": chosen,
                "next_action": decision,
                "current_attempt": self.current_attempt,
                "mastery_touched": False,
                "started_count": len(self.started_plan_item_ids),
                "idempotent": True,
            }
        kps = self._l4_ids(list(decision.get("knowledge_point_ids") or ()))
        if TRIAL_L4 not in kps:
            kps = [TRIAL_L4, *kps]
        if not kps:
            raise ValueError("next action has no knowledge_point_ids")
        question = self._select_objective(kps)
        if question is None:
            raise ValueError(f"no published objective item for {kps}")
        item = get_content_engine().store.require(question.content_item_id)
        spec = dict(question.spec or {})
        kind_raw = str(spec.get("kind") or "multiple_choice")
        if kind_raw in {"mc", "multiple_choice"}:
            kind = ItemKind.MULTIPLE_CHOICE
            answer = str(spec.get("answer") or "")
            answer_key = (answer,) if answer else tuple()
        elif kind_raw in {"fill", "fill_blank"}:
            kind = ItemKind.FILL_BLANK
            accepted = spec.get("accepted") or spec.get("answer")
            if isinstance(accepted, list):
                answer_key = tuple(str(a) for a in accepted)
            else:
                answer_key = (str(accepted),) if accepted else tuple()
        else:
            raise ValueError("TP-41 attempt requires an objective item")
        l4s = self._l4_ids(list(question.knowledge_point_ids))
        grain = self._grain_for(l4s[0])
        assessment_item = AssessmentItem(
            item_id=str(question.id),
            kind=kind,
            knowledge_point_ids=tuple(l4s),
            competency=DEFAULT_FSRS_COMPETENCY,
            answer_key=answer_key,
        )
        assessment = self.assessment.create(
            student=student,
            purpose=AssessmentPurpose.FORMATIVE,
            items=(assessment_item,),
            occurred_at=self.now(),
        )
        self.assessment.start(
            assessment.assessment_id, student=student, occurred_at=self.now()
        )
        options = spec.get("options") if isinstance(spec.get("options"), dict) else None
        self.current_attempt = {
            "assessment_id": str(assessment.assessment_id),
            "item_id": assessment_item.item_id,
            "question_id": str(question.id),
            "stem": question.stem,
            "kind": kind.value,
            "options": {str(k): str(v) for k, v in options.items()} if options else None,
            "knowledge_point_ids": l4s,
            "grain": grain,
            "plan_item_id": str(chosen) if chosen else None,
            "content_item_id": str(item.id),
        }
        return {
            "started": True,
            "plan_item_id": chosen,
            "next_action": decision,
            "current_attempt": self.current_attempt,
            "mastery_touched": False,
            "started_count": len(self.started_plan_item_ids),
        }

    def _emit_mastery_updated(
        self,
        *,
        student_id: UUID,
        evidence_id: UUID,
        kp_id: str,
        grain: str,
        state: BktSkillState,
        card: FsrsMemoryState,
        snap: Any,
    ) -> EventEnvelope:
        event = EventEnvelope.create(
            event_type=EVENT_MASTERY_UPDATED,
            student_id=student_id,
            producer_context=PRODUCER_MASTERY,
            payload={
                "evidence_id": str(evidence_id),
                "knowledge_point_id": kp_id,
                "grain": grain,
                "l2_fallback": grain == "l2_fallback",
                "mastery_state": {
                    "student_id": str(student_id),
                    "knowledge_point_id": kp_id,
                    "p_know": state.p_know,
                    "p_init": state.params.p_init,
                    "p_learn": state.params.p_learn,
                    "p_slip": state.params.p_slip,
                    "p_guess": state.params.p_guess,
                    "retrievability": float(card.retrievability),
                    "stability_days": float(card.stability_days),
                    "difficulty": float(card.difficulty),
                    "fsrs_due_at": _iso(card.fsrs_due_at) if card.fsrs_due_at else None,
                    "last_rating": card.last_rating,
                    "transfer_readiness": state.transfer_readiness,
                    "confidence_of_estimate": state.confidence_of_estimate,
                    "grain": grain,
                    "algorithm_bkt": state.algorithm_bkt,
                    "algorithm_fsrs": card.algorithm_fsrs,
                    "updated_at": _iso(state.updated_at),
                    "last_event_id": str(state.last_event_id) if state.last_event_id else None,
                    "observation_count": state.observation_count,
                    "card_payload": dict(card.card_payload),
                },
                "mastery_snapshot": snap.to_dict(),
            },
            occurred_at=self.now(),
            causation_id=evidence_id,
        )
        self.store.append(event)
        return event

    def submit_answer(
        self,
        *,
        student_id: UUID,
        assessment_id: UUID,
        item_id: str,
        response: str,
        hint_level: int = 0,
    ) -> dict[str, Any]:
        student = self.student()
        if student.student_id != student_id:
            raise ValueError("Phase 1 only student A")
        key = str(assessment_id)
        if key in self.submissions:
            cached = dict(self.submissions[key])
            cached["idempotent"] = True
            return cached
        assessment = self.assessment.registry.require(assessment_id)
        p_before = {
            kp: st.p_know for kp, st in self.bkt.items()
        }
        if assessment.state is not AssessmentState.STARTED:
            raise ValueError(f"assessment not Started: {assessment.state.value}")
        updated, graded = self.assessment.record_attempt(
            assessment_id,
            student=student,
            item_id=item_id,
            response=response,
            hint_level=hint_level,
        )
        del updated
        self.assessment.submit(
            assessment_id, student=student, occurred_at=self.now()
        )
        assessment, evidences = self.assessment.evaluate(
            assessment_id, student=student, commit_evidence=True, occurred_at=self.now()
        )
        committed = next(
            (e for e in evidences if e.status == EvidenceStatus.COMMITTED.value),
            None,
        )
        if committed is None:
            raise ValueError("evaluate did not commit Evidence")
        kp_id = self._l4_ids(list(committed.knowledge_point_ids))[0]
        grain = self._grain_for(kp_id)
        prior = self.bkt.get(kp_id)
        if prior is None:
            prior = initial_state(
                student_id=student.student_id,
                knowledge_point_id=kp_id,
                graph=self._graph,
                params=DEFAULT_BKT_PARAMS,
                updated_at=self.now(),
            )
        new_bkt, snap = apply_observation_from_evidence(
            evidence=committed,
            graph=self._graph,
            state=prior,
            knowledge_point_id=kp_id,
            updated_at=self.now(),
        )
        new_fsrs = apply_review_from_evidence(
            evidence=committed,
            graph=self._graph,
            state=self.fsrs.get(kp_id),
            knowledge_point_id=kp_id,
            review_datetime=self.now(),
        )
        if snap is None:
            snap = take_snapshot(
                new_bkt,
                taken_at=self.now(),
                retrievability=float(new_fsrs.retrievability),
                stability_days=float(new_fsrs.stability_days),
                difficulty=float(new_fsrs.difficulty),
                fsrs_due_at=new_fsrs.fsrs_due_at,
                last_rating=new_fsrs.last_rating,
            )
        self.bkt[kp_id] = new_bkt
        self.fsrs[kp_id] = new_fsrs
        self._emit_mastery_updated(
            student_id=student.student_id,
            evidence_id=committed.evidence_id,
            kp_id=kp_id,
            grain=grain,
            state=new_bkt,
            card=new_fsrs,
            snap=snap,
        )
        mistake_id = None
        mistake_state = None
        if not graded.attempt.is_correct:
            mistake = get_mistake_runtime().service.create(
                student=student,
                source_attempt_id=graded.attempt.attempt_id,
                occurred_at=self.now(),
            )
            mistake_id = str(mistake.mistake_id)
            mistake_state = mistake.state.value
            if mistake.state == MistakeState.RESOLVED:
                raise ValueError("un-reassessed mistake must not be Resolved")
        goal = self.active_goal()
        plan_adapted = False
        if goal is not None:
            audit = self._ensure_plan(student, goal, adapt=True)
            plan_adapted = audit == "plan_adapted"
        next_action = self.project()["next_action"]
        self.current_attempt = None
        feedback = {
            "assessment_id": key,
            "correct": bool(graded.attempt.is_correct),
            "evidence_id": str(committed.evidence_id),
            "evidence_status": committed.status,
            "mastery_updated": True,
            "p_know_before": p_before.get(kp_id),
            "p_know_after": new_bkt.p_know,
            "grain": grain,
            "l2_fallback": grain == "l2_fallback",
            "plan_adapted": plan_adapted,
            "adaptation_audit": self.last_adaptation_audit,
            "mistake_id": mistake_id,
            "mistake_state": mistake_state,
            "next_action": next_action,
            "mastery_touched": True,
            "idempotent": False,
        }
        self.last_feedback = feedback
        self.submissions[key] = feedback
        return feedback

    def apply_event(self, event: EventEnvelope) -> None:
        """Fold events after process restart (TP-37 replay)."""
        et = event.event_type
        payload = dict(event.payload)
        if et == EVENT_GOAL_CREATED:
            gid = UUID(str(payload["goal_id"]))
            if self.goal_service.registry.get(gid) is not None:
                return
            profiles_raw = payload.get("subject_target_profiles") or ()
            profiles = tuple(
                SubjectTargetProfile.from_mapping(p) for p in profiles_raw
            ) or (
                SubjectTargetProfile(
                    subject=Subject.MATHEMATICS.value,
                    topic_targets=(
                        TopicTarget(
                            l2_id=TRIAL_L2,
                            target_bloom_level="apply",
                            target_l4_ids=(TRIAL_L4,),
                        ),
                    ),
                ),
            )
            goal = LearningGoal(
                goal_id=gid,
                student_id=event.student_id,
                title=str(payload.get("title") or "深圳中考数学"),
                state=GoalState.DRAFT,
                success_criteria=dict(payload.get("success_criteria") or {}),
                domain_ids=tuple(payload.get("domain_ids") or (TRIAL_L4,)),
                subject_target_profiles=profiles,
                time_policy_ref=payload.get("time_policy_ref") or TIME_POLICY_REF,
                target_school=payload.get("target_school"),
                reference_cutoff=None,
                deadline=None,
                created_at=event.occurred_at,
                updated_at=event.occurred_at,
                last_event_id=event.event_id,
            )
            self.goal_service.registry.put(goal)
            return
        if et == EVENT_GOAL_ACTIVATED:
            gid = UUID(str(payload["goal_id"]))
            goal = self.goal_service.registry.get(gid)
            if goal is None:
                return
            self.goal_service.registry.put(
                goal.with_state(
                    GoalState.ACTIVE,
                    event_id=event.event_id,
                    updated_at=event.occurred_at,
                )
            )
            return
        if et == EVENT_MASTERY_UPDATED:
            state = payload.get("mastery_state")
            if not isinstance(state, dict):
                return
            kp = str(state["knowledge_point_id"])
            grain = str(state.get("grain") or "l4")
            student_id = event.student_id
            self.bkt[kp] = initial_state(
                student_id=student_id,
                knowledge_point_id=kp,
                graph=self._graph,
                updated_at=event.occurred_at,
            )
            # Fold p_know / counts from payload (deterministic snapshot, not a second formula).
            base = self.bkt[kp]
            from ailos_domain.mastery.models import BktSkillKey, BktSkillState

            self.bkt[kp] = BktSkillState(
                key=BktSkillKey(
                    student_id=student_id, knowledge_point_id=kp, grain=grain
                ),
                p_know=float(state["p_know"]),
                params=base.params,
                algorithm_bkt=base.algorithm_bkt,
                observation_count=int(state.get("observation_count") or 1),
                confidence_of_estimate=float(state.get("confidence_of_estimate") or 0.0),
                transfer_readiness=float(state.get("transfer_readiness") or 0.0),
                updated_at=event.occurred_at,
                last_event_id=event.event_id,
            )
            self.fsrs[kp] = FsrsMemoryState(
                key=FsrsCardKey(
                    student_id=student_id,
                    knowledge_point_id=kp,
                    competency=DEFAULT_FSRS_COMPETENCY,
                    grain=grain if grain in {"l4", "l2_fallback"} else "l4",
                ),
                stability_days=(
                    float(state["stability_days"])
                    if state.get("stability_days") is not None
                    else None
                ),
                difficulty=(
                    float(state["difficulty"]) if state.get("difficulty") is not None else None
                ),
                retrievability=float(state.get("retrievability") or 0.0),
                fsrs_due_at=_parse_dt(state.get("fsrs_due_at")),
                last_rating=(
                    int(state["last_rating"]) if state.get("last_rating") is not None else None
                ),
                last_review_at=event.occurred_at,
                algorithm_fsrs=str(state.get("algorithm_fsrs") or ALGORITHM_FSRS),
                card_payload=dict(payload.get("card_payload") or state.get("card_payload") or {}),
            )
            return
        if et == "ConstraintRecalculated":
            self.last_constraint_event_id = str(event.event_id)
            return
        if et == "AssessmentStarted":
            # current_attempt rebuilt lazily; start command is not required after restart
            return
        if et in {"PlanGenerated", "PlanAdapted"}:
            self.last_adaptation_audit = (
                "plan_adapted" if et == "PlanAdapted" else "plan_generated"
            )
            self.last_plan_payload = {
                "plan_id": payload.get("plan_id"),
                "goal_id": payload.get("goal_id"),
                "version": payload.get("version"),
                "state": payload.get("state"),
                "item_ids": list(payload.get("item_ids") or []),
                "critical_chain": list(payload.get("critical_chain") or []),
                "requires_replanning": payload.get("requires_replanning"),
            }


_runtime: LearningLoopRuntime | None = None


def get_learning_loop() -> LearningLoopRuntime:
    global _runtime
    if _runtime is None:
        _runtime = LearningLoopRuntime()
    return _runtime


def reset_learning_loop() -> None:
    global _runtime
    _runtime = None
