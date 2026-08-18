"""TP-41 student learning loop — orchestrate existing domain services only.

Reuses TP-11 Goal, TP-15 Assessment, TP-07 Evidence, TP-08/09 FSRS+BKT,
TP-13 Planning, TP-16 Constraint, TP-17 Mistake. No parallel formulas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.assessment import (
    AssessmentItem,
    AssessmentPurpose,
    AssessmentService,
    AssessmentState,
    ItemKind,
)
from ailos_domain.assessment.models import Assessment
from ailos_domain.constraint import ConstraintEngine
from ailos_domain.constraint.inputs import ConstraintTwinInput, ForgettingSignal
from ailos_domain.content import ItemSelector
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.evidence import EvidencePipeline, EvidenceStatus
from ailos_domain.evidence.models import Evidence
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.forgetting.models import (
    ALGORITHM_FSRS,
    DEFAULT_FSRS_COMPETENCY,
    FsrsCardKey,
    FsrsMemoryState,
)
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
from ailos_domain.mastery.models import DEFAULT_BKT_PARAMS, BktSkillState
from ailos_domain.mastery.read_model import read_view_from_snapshot
from ailos_domain.mastery.service import apply_observation_from_evidence, initial_state
from ailos_domain.mastery.snapshot import take_snapshot
from ailos_domain.mistake.models import MistakeState
from ailos_domain.planning import PlanService, generous_evening_windows
from ailos_domain.planning.buffers import requires_replanning
from ailos_domain.planning.chain import EmptyCriticalChainError
from ailos_domain.planning.errors import PlanValidationError
from ailos_domain.planning.models import LearningPlan, PlanState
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
from ailos_api.settings_runtime import get_settings_runtime

TIME_POLICY_REF = "time-policy:a"
TWIN_VERSION = "twin:v1"
EVENT_MASTERY_UPDATED = "MasteryUpdated"
EVENT_NEXT_ACTION_ISSUED = "NextActionIssued"
PRODUCER_MASTERY = "mastery.bkt_fsrs"
PRODUCER_NEXT_ACTION = "decision.next_action"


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
        # Content comes from API hydrate / explicit CLI publish — never phase1-fixture.
        self._completed_event_to_assessment: dict[UUID, str] = {}
        self._evidence_to_assessment: dict[str, str] = {}

    def now(self) -> datetime:
        return self._now or _utc_now()

    def set_clock(self, at: datetime | None) -> None:
        self._now = at

    def student(self) -> Student:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        if student.get_time_profile(TIME_POLICY_REF) is None:
            student.attach_time_profile(
                TimeProfile(time_policy_id=TIME_POLICY_REF, student_id=student.student_id)
            )
        return student

    def _l2_for_node(self, node_id: str) -> str | None:
        node = self._graph.get_node(node_id)
        while node is not None:
            if int(node.level) == 2:
                return node.id
            if not node.parent_id:
                return None
            node = self._graph.get_node(node.parent_id)
        return None

    def _profiles_from_domains(
        self, domain_ids: tuple[str, ...]
    ) -> tuple[SubjectTargetProfile, ...]:
        by_l2: dict[str, list[str]] = {}
        for did in domain_ids:
            node = self._graph.get_node(did)
            if node is None:
                continue
            if int(node.level) == 4:
                l2 = self._l2_for_node(did) or did
                by_l2.setdefault(l2, []).append(did)
            elif int(node.level) == 2:
                by_l2.setdefault(did, [])
            else:
                l2 = self._l2_for_node(did)
                if l2:
                    by_l2.setdefault(l2, [])
        if not by_l2:
            raise ValueError("domain_ids must resolve to published L2/L4 knowledge nodes")
        topics = tuple(
            TopicTarget(
                l2_id=l2,
                target_bloom_level="apply",
                target_l4_ids=tuple(l4s) if l4s else (),
            )
            for l2, l4s in sorted(by_l2.items())
        )
        return (
            SubjectTargetProfile(
                subject=Subject.MATHEMATICS.value,
                topic_targets=topics,
            ),
        )

    def _default_domain_ids(self, student: Student) -> tuple[str, ...]:
        """Derive focus L4 from published items in enabled_subjects — no hardcode."""
        enabled = student.profile.enabled_subjects
        store = get_content_engine().store
        found: list[str] = []
        for q in store.questions_published():
            item = store.require(q.content_item_id)
            if item.subject not in enabled:
                continue
            if item.l4_id:
                found.append(item.l4_id)
        unique = sorted(set(found))
        if not unique:
            raise ValueError(
                "no published L4 for enabled_subjects; "
                "run publish_p1_pack or pass domain_ids"
            )
        return (unique[0],)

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
            # Stable audit — exception type name only, never message / traceback.
            self.last_adaptation_audit = (
                f"no_adaptation:plan_blocked:{type(exc).__name__}"
            )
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
            domains = list(goal.domain_ids) if goal is not None else []
            first = str(chain[0]) if chain else (domains[0] if domains else "")
            if not first:
                decision = None
            else:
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
        self.rebuild_last_feedback_from_events()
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
        domains = tuple(domain_ids) if domain_ids else self._default_domain_ids(student)
        profiles = self._profiles_from_domains(domains)
        draft = self.goal_service.create(
            student=student,
            title=title or "深圳中考数学",
            success_criteria=success_criteria
            or {
                "description": f"聚焦 {', '.join(domains)} 达到应用层级",
            },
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
        goal = self.active_goal()
        if not kps and goal is not None:
            kps = self._l4_ids(list(goal.domain_ids))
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
        options = spec.get("options") if isinstance(spec.get("options"), dict) else None
        options_view = (
            {str(k): str(v) for k, v in options.items()} if options else None
        )
        attempt_view = {
            "assessment_id": str(assessment.assessment_id),
            "item_id": assessment_item.item_id,
            "question_id": str(question.id),
            "stem": question.stem,
            "kind": kind.value,
            "options": options_view,
            "knowledge_point_ids": l4s,
            "grain": grain,
            "plan_item_id": str(chosen) if chosen else None,
            "content_item_id": str(item.id),
            "attempt_id": str(assessment.assessment_id),
        }
        self.assessment.start(
            assessment.assessment_id,
            student=student,
            occurred_at=self.now(),
            attempt_snapshot=attempt_view,
        )
        self.current_attempt = dict(attempt_view)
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
        p_know_before: float | None,
    ) -> EventEnvelope:
        """Emit MasteryUpdated *before* Constraint/Plan. No downstream feedback payload."""
        payload: dict[str, Any] = {
            "evidence_id": str(evidence_id),
            "knowledge_point_id": kp_id,
            "grain": grain,
            "l2_fallback": grain == "l2_fallback",
            "p_know_before": p_know_before,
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
        }
        event = EventEnvelope.create(
            event_type=EVENT_MASTERY_UPDATED,
            student_id=student_id,
            producer_context=PRODUCER_MASTERY,
            payload=payload,
            occurred_at=self.now(),
            causation_id=evidence_id,
        )
        self.store.append(event)
        return event

    def _emit_next_action_issued(
        self,
        *,
        student_id: UUID,
        evidence_id: UUID,
        assessment_id: str,
        plan_adapted: bool,
        adaptation_audit: str,
        next_action: dict[str, Any] | None,
    ) -> EventEnvelope:
        """Persist decision record after Constraint/Plan (EVENT_MODEL NextActionIssued)."""
        payload: dict[str, Any] = {
            "evidence_id": str(evidence_id),
            "assessment_id": assessment_id,
            "plan_adapted": bool(plan_adapted),
            "adaptation_audit": adaptation_audit,
            "next_action": dict(next_action) if isinstance(next_action, dict) else next_action,
        }
        event = EventEnvelope.create(
            event_type=EVENT_NEXT_ACTION_ISSUED,
            student_id=student_id,
            producer_context=PRODUCER_NEXT_ACTION,
            payload=payload,
            occurred_at=self.now(),
            causation_id=evidence_id,
        )
        self.store.append(event)
        return event

    def rebuild_last_feedback_from_events(self) -> dict[str, Any] | None:
        """Deterministic Query projection of last_feedback after full event replay.

        Mastery/mistake fields from Evidence/Mastery/Mistake; adaptation_audit and
        next_action from the linked NextActionIssued (never MasteryUpdated.feedback).
        """
        events = list(self.store.list_all())
        last_ev_idx = -1
        last_evidence: Evidence | None = None
        for i, event in enumerate(events):
            if event.event_type != "EvidenceCreated":
                continue
            if event.payload.get("transition") != "commit":
                continue
            raw = event.payload.get("evidence")
            if not isinstance(raw, dict):
                continue
            eid = UUID(str(raw["evidence_id"]))
            found = self.evidence.registry.get(eid)
            if found is None:
                continue
            last_ev_idx = i
            last_evidence = found
        if last_evidence is None or last_ev_idx < 0:
            self.last_feedback = None
            return None
        eid = str(last_evidence.evidence_id)
        aid = self._evidence_to_assessment.get(eid)
        mastery_idx = -1
        mastery_payload: dict[str, Any] | None = None
        for i in range(last_ev_idx + 1, len(events)):
            event = events[i]
            if event.event_type != EVENT_MASTERY_UPDATED:
                continue
            if str(event.payload.get("evidence_id") or "") != eid:
                continue
            mastery_idx = i
            mastery_payload = dict(event.payload)
            break
        mistake_id = None
        mistake_state = None
        bound = len(events)
        for i in range(last_ev_idx + 1, len(events)):
            et = events[i].event_type
            if et == EVENT_NEXT_ACTION_ISSUED:
                bound = i
                break
            if et == "EvidenceCreated":
                bound = i
                break
            if et == EVENT_MASTERY_UPDATED and str(
                events[i].payload.get("evidence_id") or ""
            ) != eid:
                bound = i
                break
        for event in events[last_ev_idx + 1 : bound]:
            if event.event_type != "MistakeCreated":
                continue
            mid = str(event.payload.get("mistake_id") or event.payload.get("id") or "")
            if not mid:
                continue
            mistake_id = mid
            mist = get_mistake_runtime().service.registry.get(UUID(mid))
            mistake_state = (
                mist.state.value
                if mist is not None
                else str(event.payload.get("to_state") or "Detected")
            )
            break
        issued: dict[str, Any] | None = None
        search_from = mastery_idx + 1 if mastery_idx >= 0 else last_ev_idx + 1
        for event in events[search_from:]:
            if event.event_type == EVENT_MASTERY_UPDATED:
                break
            if event.event_type == "EvidenceCreated":
                break
            if event.event_type != EVENT_NEXT_ACTION_ISSUED:
                continue
            if str(event.payload.get("evidence_id") or "") != eid:
                continue
            issued = dict(event.payload)
            break
        if issued is not None:
            aid = str(issued.get("assessment_id") or aid or "")
            plan_adapted = bool(issued.get("plan_adapted"))
            audit = str(issued.get("adaptation_audit") or "none")
            next_action = issued.get("next_action")
            if isinstance(next_action, dict):
                next_action = dict(next_action)
            self.last_adaptation_audit = audit
        else:
            # No inventing buffers_ok — NextActionIssued is the authority for audit/NA.
            plan_adapted = False
            audit = "none"
            next_action = None
        if not aid:
            self.last_feedback = None
            return None
        state = (mastery_payload or {}).get("mastery_state") or {}
        grain = str((mastery_payload or {}).get("grain") or state.get("grain") or "l4")
        p_before = (mastery_payload or {}).get("p_know_before")
        if p_before is not None:
            p_before = float(p_before)
        p_after = float(state["p_know"]) if state.get("p_know") is not None else None
        feedback = {
            "assessment_id": aid,
            "correct": last_evidence.polarity == "+",
            "evidence_id": eid,
            "evidence_status": last_evidence.status,
            "mastery_updated": mastery_payload is not None,
            "p_know_before": p_before,
            "p_know_after": p_after,
            "grain": grain,
            "l2_fallback": grain == "l2_fallback",
            "plan_adapted": plan_adapted,
            "adaptation_audit": audit,
            "mistake_id": mistake_id,
            "mistake_state": mistake_state,
            "next_action": next_action,
            "mastery_touched": mastery_payload is not None,
            "idempotent": False,
        }
        self.last_feedback = feedback
        self.submissions[aid] = feedback
        return feedback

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
        p_know_before = p_before.get(kp_id)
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
        # Causal order: EvidenceCreated (already) → MasteryUpdated → Constraint → Plan
        self._emit_mastery_updated(
            student_id=student.student_id,
            evidence_id=committed.evidence_id,
            kp_id=kp_id,
            grain=grain,
            state=new_bkt,
            card=new_fsrs,
            snap=snap,
            p_know_before=p_know_before,
        )
        self._evidence_to_assessment[str(committed.evidence_id)] = key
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
        self.current_attempt = None
        next_action = self.project()["next_action"]
        adaptation_audit = self.last_adaptation_audit
        self._emit_next_action_issued(
            student_id=student.student_id,
            evidence_id=committed.evidence_id,
            assessment_id=key,
            plan_adapted=plan_adapted,
            adaptation_audit=adaptation_audit,
            next_action=next_action if isinstance(next_action, dict) else None,
        )
        feedback = {
            "assessment_id": key,
            "correct": bool(graded.attempt.is_correct),
            "evidence_id": str(committed.evidence_id),
            "evidence_status": committed.status,
            "mastery_updated": True,
            "p_know_before": p_know_before,
            "p_know_after": new_bkt.p_know,
            "grain": grain,
            "l2_fallback": grain == "l2_fallback",
            "plan_adapted": plan_adapted,
            "adaptation_audit": adaptation_audit,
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
            domains = tuple(str(d) for d in (payload.get("domain_ids") or ()))
            profiles_raw = payload.get("subject_target_profiles") or ()
            if profiles_raw:
                profiles = tuple(
                    SubjectTargetProfile.from_mapping(p) for p in profiles_raw
                )
            elif domains:
                profiles = self._profiles_from_domains(domains)
            else:
                raise ValueError("GoalCreated payload missing domain_ids/profiles")
            goal = LearningGoal(
                goal_id=gid,
                student_id=event.student_id,
                title=str(payload.get("title") or "深圳中考数学"),
                state=GoalState.DRAFT,
                success_criteria=dict(payload.get("success_criteria") or {}),
                domain_ids=domains,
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
            eid = str(payload.get("evidence_id") or "")
            aid = self._evidence_to_assessment.get(eid)
            if aid and aid in self.submissions:
                fb = dict(self.submissions[aid])
                fb["mastery_updated"] = True
                fb["p_know_before"] = (
                    float(payload["p_know_before"])
                    if payload.get("p_know_before") is not None
                    else fb.get("p_know_before")
                )
                fb["p_know_after"] = float(state["p_know"])
                fb["grain"] = grain
                fb["l2_fallback"] = grain == "l2_fallback"
                fb["mastery_touched"] = True
                self.submissions[aid] = fb
                self.last_feedback = fb
            return
        if et == "ConstraintRecalculated":
            self.last_constraint_event_id = str(event.event_id)
            from ailos_domain.constraint.engine import project_constraint_from_events

            snap = project_constraint_from_events([event])
            if snap is not None:
                self.constraints.registry.put(snap)
            return
        if et == "AssessmentStarted":
            aid = UUID(str(payload["assessment_id"]))
            items_raw = payload.get("items") or ()
            items = tuple(AssessmentItem.from_mapping(i) for i in items_raw)
            if not items:
                return
            assessment = Assessment(
                assessment_id=aid,
                student_id=event.student_id,
                purpose=AssessmentPurpose(str(payload.get("purpose") or "formative")),
                state=AssessmentState.STARTED,
                items=items,
                allowed_scaffold=int(payload.get("allowed_scaffold") or 3),
                attempts=(),
                created_at=event.occurred_at,
                updated_at=event.occurred_at,
                last_event_id=event.event_id,
            )
            self.assessment.registry.put(assessment)
            snap = payload.get("attempt_snapshot")
            if isinstance(snap, dict) and snap.get("stem") is not None:
                self.current_attempt = {
                    "assessment_id": str(aid),
                    "item_id": str(snap.get("item_id") or items[0].item_id),
                    "question_id": str(snap.get("question_id") or items[0].item_id),
                    "stem": str(snap.get("stem") or ""),
                    "kind": str(snap.get("kind") or items[0].kind.value),
                    "options": (
                        {str(k): str(v) for k, v in dict(snap["options"]).items()}
                        if isinstance(snap.get("options"), dict)
                        else None
                    ),
                    "knowledge_point_ids": list(
                        snap.get("knowledge_point_ids") or items[0].knowledge_point_ids
                    ),
                    "grain": str(snap.get("grain") or "l4"),
                    "plan_item_id": snap.get("plan_item_id"),
                    "content_item_id": snap.get("content_item_id"),
                    "attempt_id": str(
                        snap.get("attempt_id") or snap.get("assessment_id") or aid
                    ),
                }
                return
            item = items[0]
            stem = ""
            options = None
            content_item_id = None
            try:
                qid = UUID(str(item.item_id))
                question = get_content_engine().store.get_question(qid)
            except Exception:
                question = None
            if question is not None:
                stem = question.stem
                spec = dict(question.spec or {})
                raw_opts = spec.get("options")
                if isinstance(raw_opts, dict):
                    options = {str(k): str(v) for k, v in raw_opts.items()}
                content_item_id = str(question.content_item_id)
            l4s = list(item.knowledge_point_ids)
            grain = self._grain_for(l4s[0]) if l4s else "l4"
            self.current_attempt = {
                "assessment_id": str(aid),
                "item_id": item.item_id,
                "question_id": item.item_id,
                "stem": stem,
                "kind": item.kind.value,
                "options": options,
                "knowledge_point_ids": l4s,
                "grain": grain,
                "plan_item_id": None,
                "content_item_id": content_item_id,
                "attempt_id": str(aid),
            }
            return
        if et == "AssessmentSubmitted":
            aid = UUID(str(payload["assessment_id"]))
            existing = self.assessment.registry.get(aid)
            if existing is None:
                return
            self.assessment.registry.put(
                existing.with_state(
                    AssessmentState.SUBMITTED,
                    event_id=event.event_id,
                    updated_at=event.occurred_at,
                )
            )
            return
        if et == "AssessmentCompleted":
            aid = str(payload["assessment_id"])
            self._completed_event_to_assessment[event.event_id] = aid
            existing = self.assessment.registry.get(UUID(aid))
            if existing is not None:
                self.assessment.registry.put(
                    existing.with_state(
                        AssessmentState.EVALUATED,
                        event_id=event.event_id,
                        updated_at=event.occurred_at,
                    )
                )
            self.current_attempt = None
            return
        if et == "EvidenceCreated":
            raw = payload.get("evidence")
            if not isinstance(raw, dict):
                return
            try:
                evidence = Evidence(
                    evidence_id=UUID(str(raw["evidence_id"])),
                    student_id=UUID(str(raw["student_id"])),
                    event_ids=tuple(UUID(str(i)) for i in (raw.get("event_ids") or ())),
                    knowledge_point_ids=tuple(
                        str(k) for k in (raw.get("knowledge_point_ids") or ())
                    ),
                    competency=str(raw.get("competency") or "apply"),
                    type=str(raw["type"]),
                    polarity=str(raw.get("polarity") or "+"),
                    weight=float(raw.get("weight") or 0.0),
                    validity=dict(raw.get("validity") or {}),
                    confidence=float(raw.get("confidence") or 0.0),
                    status=str(raw.get("status") or "proposed"),
                    algorithm=str(raw.get("algorithm") or "rule"),
                    created_at=_parse_dt(raw.get("created_at")) or event.occurred_at,
                    weight_table_version=str(
                        raw.get("weight_table_version") or "v1"
                    ),
                )
            except Exception:
                return
            self.evidence.registry.put(evidence)
            if payload.get("transition") != "commit":
                return
            aid = None
            for eid in evidence.event_ids:
                if eid in self._completed_event_to_assessment:
                    aid = self._completed_event_to_assessment[eid]
                    break
            if aid is None:
                return
            self._evidence_to_assessment[str(evidence.evidence_id)] = aid
            feedback = {
                "assessment_id": aid,
                "correct": evidence.polarity == "+",
                "evidence_id": str(evidence.evidence_id),
                "evidence_status": evidence.status,
                "mastery_updated": False,
                "p_know_before": None,
                "p_know_after": None,
                "grain": self._grain_for(
                    list(evidence.knowledge_point_ids)[0]
                )
                if evidence.knowledge_point_ids
                else "l4",
                "l2_fallback": False,
                "plan_adapted": False,
                "adaptation_audit": self.last_adaptation_audit,
                "mistake_id": None,
                "mistake_state": None,
                "next_action": None,
                "mastery_touched": False,
                "idempotent": False,
            }
            self.submissions[aid] = feedback
            self.last_feedback = feedback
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
            plan = self._plan_from_event_payload(payload, event)
            if plan is not None:
                if et == "PlanAdapted":
                    prev_id = payload.get("supersedes_plan_id")
                    if prev_id:
                        old = self.plans.registry.get(UUID(str(prev_id)))
                        if old is not None and old.state == PlanState.ACTIVE:
                            self.plans.registry.put(
                                old.with_state(
                                    PlanState.SUPERCEDED,
                                    last_event_id=old.last_event_id,
                                    updated_at=event.occurred_at,
                                )
                            )
                self.plans.registry.put(plan)
            return
        if et == EVENT_NEXT_ACTION_ISSUED:
            self.last_adaptation_audit = str(
                payload.get("adaptation_audit") or self.last_adaptation_audit
            )
            return


    def _plan_from_event_payload(
        self, payload: dict[str, Any], event: EventEnvelope
    ) -> LearningPlan | None:
        """Rebuild LearningPlan from PlanGenerated/PlanAdapted payload (incl. items)."""
        from ailos_domain.planning.models import (
            BufferAllocation,
            BufferColor,
            BufferKind,
            CriticalLearningChain,
            ElevateTimeRequest,
            PlanBuffers,
            PlanItem,
        )
        from ailos_domain.time.schedule import ScheduleItemKind

        try:
            plan_id = UUID(str(payload["plan_id"]))
            goal_id = UUID(str(payload["goal_id"]))
        except Exception:
            return None
        items_raw = payload.get("items") or ()
        items: list[PlanItem] = []
        for raw in items_raw:
            if not isinstance(raw, dict):
                continue
            try:
                items.append(
                    PlanItem(
                        item_id=str(raw["item_id"]),
                        kind=ScheduleItemKind(str(raw["kind"])),
                        duration_minutes=int(raw["duration_minutes"]),
                        knowledge_point_ids=tuple(
                            str(k) for k in (raw.get("knowledge_point_ids") or ())
                        ),
                        predecessors=tuple(
                            str(p) for p in (raw.get("predecessors") or ())
                        ),
                        buffer_kind=(
                            BufferKind(str(raw["buffer_kind"]))
                            if raw.get("buffer_kind")
                            else None
                        ),
                        is_drum=bool(raw.get("is_drum", False)),
                        suppresses_new_lesson=bool(
                            raw.get("suppresses_new_lesson", False)
                        ),
                        label=str(raw["label"]) if raw.get("label") is not None else None,
                    )
                )
            except Exception:
                continue
        buf_raw = payload.get("buffers") or {}

        def _alloc(key: str, kind: BufferKind) -> BufferAllocation:
            row = buf_raw.get(key) if isinstance(buf_raw, dict) else None
            if not isinstance(row, dict):
                return BufferAllocation(kind=kind, allocated_minutes=0)
            return BufferAllocation(
                kind=kind,
                allocated_minutes=int(row.get("allocated_minutes") or 0),
                color=BufferColor(str(row.get("color") or "green")),
                consumption_ratio=float(row.get("consumption_ratio") or 0.0),
                planned_mastery=(
                    float(row["planned_mastery"])
                    if row.get("planned_mastery") is not None
                    else None
                ),
                actual_mastery=(
                    float(row["actual_mastery"])
                    if row.get("actual_mastery") is not None
                    else None
                ),
                label=str(row["label"]) if row.get("label") is not None else None,
            )

        buffers = PlanBuffers(
            review=_alloc("review", BufferKind.REVIEW),
            forgetting=_alloc("forgetting", BufferKind.FORGETTING),
            schedule=_alloc("schedule", BufferKind.SCHEDULE),
            exam=_alloc("exam", BufferKind.EXAM),
        )
        detail = payload.get("critical_chain_detail")
        node_ids = tuple(str(x) for x in (payload.get("critical_chain") or ()))
        if isinstance(detail, dict) and detail.get("node_ids"):
            weights = tuple(float(w) for w in (detail.get("weights") or ()))
            if len(weights) != len(detail["node_ids"]):
                weights = tuple(1.0 for _ in detail["node_ids"])
            chain = CriticalLearningChain(
                node_ids=tuple(str(x) for x in detail["node_ids"]),
                weights=weights,
                target_ids=frozenset(str(x) for x in (detail.get("target_ids") or ())),
                unresolved_ids=frozenset(
                    str(x) for x in (detail.get("unresolved_ids") or ())
                ),
                drum_merged=bool(detail.get("drum_merged", False)),
            )
        else:
            chain = CriticalLearningChain(
                node_ids=node_ids,
                weights=tuple(1.0 for _ in node_ids),
                target_ids=frozenset(node_ids),
                unresolved_ids=frozenset(),
            )
        elevate = None
        elev_raw = payload.get("elevate_time")
        if isinstance(elev_raw, dict):
            elevate = ElevateTimeRequest(
                reason=str(elev_raw.get("reason") or "schedule_infeasible"),
                demand_minutes=int(elev_raw.get("demand_minutes") or 0),
                available_minutes=int(elev_raw.get("available_minutes") or 0),
                solver_reasons=tuple(
                    str(r) for r in (elev_raw.get("solver_reasons") or ())
                ),
            )
        try:
            state = PlanState(str(payload.get("state") or "Active"))
        except ValueError:
            state = PlanState.ACTIVE
        supersedes = payload.get("supersedes_plan_id")
        return LearningPlan(
            plan_id=plan_id,
            goal_id=goal_id,
            student_id=event.student_id,
            twin_version=str(payload.get("twin_version") or TWIN_VERSION),
            drum_id=str(payload["drum_id"]) if payload.get("drum_id") else None,
            critical_chain=chain,
            buffers=buffers,
            items=tuple(items),
            solver_status=str(payload.get("solver_status") or "UNKNOWN"),
            version=int(payload.get("version") or 1),
            state=state,
            created_at=event.occurred_at,
            updated_at=event.occurred_at,
            last_event_id=event.event_id,
            supersedes_plan_id=UUID(str(supersedes)) if supersedes else None,
            elevate_time=elevate,
        )


_runtime: LearningLoopRuntime | None = None


def get_learning_loop() -> LearningLoopRuntime:
    global _runtime
    if _runtime is None:
        _runtime = LearningLoopRuntime()
    return _runtime


def reset_learning_loop() -> None:
    global _runtime
    _runtime = None
