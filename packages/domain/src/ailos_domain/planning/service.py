"""CCPM Planning service — chain → buffers → recall/school gates → OR-Tools → Plan events.

OR-Tools is only called via TP-12 ``load_windows_with_ortools``.
Infeasible → Goal AtRisk (TP-11 mark_at_risk) and/or ElevateTimeRequest — never silent
buffer drop (CCPM §7).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.emotion.load_reduction import (
    LoadReductionPolicy,
    evaluate_load_reduction,
    hard_l4_ids_from_graph,
)
from ailos_domain.emotion.models import EmotionState
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.forgetting.models import FsrsMemoryState
from ailos_domain.goal.models import LearningGoal
from ailos_domain.goal.risk import AtRiskRule
from ailos_domain.goal.service import GoalService
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.planning.assemble import build_plan_items, to_scheduling_request
from ailos_domain.planning.buffers import allocate_buffers, requires_replanning
from ailos_domain.planning.chain import build_critical_chain
from ailos_domain.planning.errors import EmptyCriticalChainError, PlanValidationError
from ailos_domain.planning.models import (
    DEFAULT_MASTERY_THRESHOLD,
    ElevateTimeRequest,
    LearningPlan,
    PlanState,
    new_plan_id,
    solver_status_value,
)
from ailos_domain.planning.recall import DueRecallCard, list_due_cards
from ailos_domain.planning.school_priority import evaluate_school_priority
from ailos_domain.planning.state_machine import assert_transition
from ailos_domain.planning.validate import validate_plan_structure
from ailos_domain.student import Student
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy
from ailos_domain.time.profile import DeclaredWindow, TimeProfile, total_available_minutes
from ailos_domain.time.solver import (
    ScheduleInfeasibleError,
    ScheduleSolution,
    SolverStatus,
    load_windows_with_ortools,
)

# EVENT_MODEL §1 — do not invent names.
EVENT_CRITICAL_CHAIN_BUILT = "CriticalChainBuilt"
EVENT_PLAN_GENERATED = "PlanGenerated"
EVENT_PLAN_ADAPTED = "PlanAdapted"

PLAN_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EVENT_CRITICAL_CHAIN_BUILT,
        EVENT_PLAN_GENERATED,
        EVENT_PLAN_ADAPTED,
    }
)

PRODUCER = "planning.ccpm"


@dataclass(frozen=True, slots=True)
class ScheduleInfeasibleAtRiskRule:
    """Deterministic AtRisk when OR-Tools returns infeasible (CCPM §7)."""

    def should_mark_at_risk(self, goal: LearningGoal, context: Mapping[str, Any]) -> bool:
        del goal
        return bool(context.get("schedule_infeasible"))


@dataclass
class PlanRegistry:
    _by_id: dict[UUID, LearningPlan] = field(default_factory=dict)
    _active_by_goal: dict[UUID, UUID] = field(default_factory=dict)

    def put(self, plan: LearningPlan) -> None:
        self._by_id[plan.plan_id] = plan
        if plan.state == PlanState.ACTIVE:
            self._active_by_goal[plan.goal_id] = plan.plan_id

    def get(self, plan_id: UUID) -> LearningPlan | None:
        return self._by_id.get(plan_id)

    def require(self, plan_id: UUID) -> LearningPlan:
        plan = self.get(plan_id)
        if plan is None:
            raise PlanValidationError(f"unknown plan_id {plan_id}")
        return plan

    def active_for_goal(self, goal_id: UUID) -> LearningPlan | None:
        pid = self._active_by_goal.get(goal_id)
        return self._by_id.get(pid) if pid else None


@dataclass
class PlanGenerationResult:
    plan: LearningPlan
    solution: ScheduleSolution | None
    elevate_time: ElevateTimeRequest | None
    due_cards: tuple[DueRecallCard, ...]
    school_exam_48h: bool
    chain_event_id: UUID
    plan_event_id: UUID
    load_reduction: LoadReductionPolicy | None = None


def _utc_now() -> datetime:
    return datetime.now(UTC)


class PlanService:
    """Generate / adapt LearningPlan (STATE_MACHINES §7 + CCPM pipeline)."""

    def __init__(
        self,
        store: EventStore,
        *,
        registry: PlanRegistry | None = None,
        goal_service: GoalService | None = None,
    ) -> None:
        self.store = store
        self.registry = registry or PlanRegistry()
        self.goal_service = goal_service

    def _append(
        self,
        *,
        event_type: str,
        student_id: UUID,
        payload: Mapping[str, Any],
        occurred_at: datetime | None = None,
        causation_id: UUID | None = None,
    ) -> EventEnvelope:
        event = EventEnvelope.create(
            event_type=event_type,
            student_id=student_id,
            producer_context=PRODUCER,
            payload=dict(payload),
            occurred_at=occurred_at or _utc_now(),
            causation_id=causation_id,
        )
        self.store.append(event)
        return event

    def generate_plan(
        self,
        *,
        goal: LearningGoal,
        student: Student,
        graph: KnowledgeGraph,
        time_profile: TimeProfile,
        available_windows: Sequence[DeclaredWindow],
        display_mastery: Mapping[str, float],
        school_occupancy: Sequence[DeclaredSchoolOccupancy] = (),
        fsrs_states: Sequence[FsrsMemoryState] = (),
        drum_id: str | None = None,
        drum_target_id: str | None = None,
        twin_version: str = "twin:v1",
        mastery_threshold: float = DEFAULT_MASTERY_THRESHOLD,
        forgetting_red_ids: frozenset[str] | set[str] = frozenset(),
        exam_related_kp_ids: frozenset[str] | set[str] = frozenset(),
        node_durations: dict[str, int] | None = None,
        now: datetime | None = None,
        mark_goal_at_risk_on_infeasible: bool = True,
        elevate_on_infeasible: bool = True,
        at_risk_rule: AtRiskRule | None = None,
        adapt_from: LearningPlan | None = None,
        emotion_state: EmotionState | None = None,
        load_reduction: LoadReductionPolicy | None = None,
    ) -> PlanGenerationResult:
        """Full CCPM pipeline. Adapting supersedes the previous Active plan."""
        if goal.student_id != student.student_id:
            raise PlanValidationError("goal/student mismatch")
        clock = now or _utc_now()

        # --- Solving aggregate shell ---
        version = 1 if adapt_from is None else adapt_from.version + 1
        plan_id = new_plan_id()

        # 1) Critical chain (illegal without)
        try:
            chain = build_critical_chain(
                graph,
                goal.domain_ids,
                display_mastery=display_mastery,
                forgetting_red_ids=forgetting_red_ids,
                mastery_threshold=mastery_threshold,
                drum_target_id=drum_target_id,
            )
        except EmptyCriticalChainError as exc:
            # Emit nothing durable as Active; surface as Failed shell via exception.
            raise PlanValidationError(str(exc)) from exc

        chain_event = self._append(
            event_type=EVENT_CRITICAL_CHAIN_BUILT,
            student_id=student.student_id,
            payload={
                "goal_id": str(goal.goal_id),
                "plan_id": str(plan_id),
                "critical_chain": list(chain.node_ids),
                "drum_merged": chain.drum_merged,
            },
            occurred_at=clock,
        )

        # 2) Due recall (TP-08 read) + school 48h
        due = list_due_cards(fsrs_states, now=clock)
        school = evaluate_school_priority(school_occupancy, now=clock)

        weekly_minutes = total_available_minutes(tuple(available_windows))
        forgetting_due_minutes = sum(c.estimated_minutes for c in due)
        buffers = allocate_buffers(
            weekly_available_minutes=weekly_minutes,
            forgetting_due_minutes=forgetting_due_minutes,
            exam_occupancies=school_occupancy,
            now=clock,
        )

        # 2b) TP-24 Emotion load reduction (does not alter school/recall priority).
        lr = load_reduction or evaluate_load_reduction(emotion_state)
        hard_ids = (
            hard_l4_ids_from_graph(graph, chain.node_ids) if lr.active else frozenset()
        )

        # 3) Items — recall-first + school suppress new lessons (+ emotion LR)
        items = build_plan_items(
            chain,
            buffers,
            due_cards=due,
            school=school,
            exam_related_kp_ids=exam_related_kp_ids,
            node_durations=node_durations,
            include_chain_learn=True,
            load_reduction=lr,
            hard_l4_ids=hard_ids,
        )
        validate_plan_structure(chain=chain, items=items, buffers=buffers)

        # 4) Schedule via TP-12 only
        request = to_scheduling_request(
            time_profile=time_profile,
            items=items,
            available_windows=available_windows,
            school_occupancy=school_occupancy,
        )

        elevate: ElevateTimeRequest | None = None
        solution: ScheduleSolution | None = None
        solver_status = SolverStatus.UNKNOWN.value
        plan_state = PlanState.SOLVING
        assignment_payload: dict[str, Any] = {}

        try:
            solution = load_windows_with_ortools(request, raise_on_infeasible=True)
            solver_status = solver_status_value(solution.status)
            assignment_payload = solution.to_dict()
            assert_transition(PlanState.SOLVING.value, PlanState.ACTIVE.value)
            plan_state = PlanState.ACTIVE
        except ScheduleInfeasibleError as exc:
            solver_status = SolverStatus.INFEASIBLE.value
            demand = sum(t.duration_minutes for t in request.tasks) + sum(
                b.duration_minutes for b in request.buffer_placeholders
            )
            avail = total_available_minutes(
                tuple(available_windows)
            )  # occupancy already inside solver; report window capacity
            if elevate_on_infeasible:
                elevate = ElevateTimeRequest(
                    reason="schedule_infeasible",
                    demand_minutes=demand,
                    available_minutes=avail,
                    solver_reasons=tuple(exc.reasons),
                )
            if mark_goal_at_risk_on_infeasible and self.goal_service is not None:
                live = self.goal_service.registry.require(goal.goal_id)
                if live.state.value == "Active":
                    rule = at_risk_rule or ScheduleInfeasibleAtRiskRule()
                    self.goal_service.mark_at_risk(
                        goal.goal_id,
                        student=student,
                        context={
                            "schedule_infeasible": True,
                            "reasons": list(exc.reasons),
                            "plan_id": str(plan_id),
                        },
                        rule=rule,
                        occurred_at=clock,
                    )
            assert_transition(PlanState.SOLVING.value, PlanState.FAILED.value)
            plan_state = PlanState.FAILED

        # Supersede previous active on successful adapt / generate
        if adapt_from is not None and adapt_from.state == PlanState.ACTIVE:
            assert_transition(PlanState.ACTIVE.value, PlanState.SUPERCEDED.value)
            old = adapt_from.with_state(
                PlanState.SUPERCEDED,
                last_event_id=adapt_from.last_event_id,
                updated_at=clock,
            )
            self.registry.put(old)

        event_type = (
            EVENT_PLAN_ADAPTED if adapt_from is not None else EVENT_PLAN_GENERATED
        )
        plan = LearningPlan(
            plan_id=plan_id,
            goal_id=goal.goal_id,
            student_id=student.student_id,
            twin_version=twin_version,
            drum_id=drum_id,
            critical_chain=chain,
            buffers=buffers,
            items=items,
            solver_status=solver_status,
            version=version,
            state=plan_state,
            created_at=clock,
            updated_at=clock,
            last_event_id=uuid4(),  # replaced below
            supersedes_plan_id=adapt_from.plan_id if adapt_from else None,
            elevate_time=elevate,
            assignment_payload=assignment_payload,
        )

        plan_event = self._append(
            event_type=event_type,
            student_id=student.student_id,
            payload={
                "plan_id": str(plan.plan_id),
                "goal_id": str(goal.goal_id),
                "version": version,
                "state": plan_state.value,
                "solver_status": solver_status,
                "critical_chain": list(chain.node_ids),
                "buffers": buffers.to_dict(),
                "item_ids": [i.item_id for i in items],
                "items": [i.to_dict() for i in items],
                "critical_chain_detail": chain.to_dict(),
                "drum_id": drum_id,
                "twin_version": twin_version,
                "elevate_time": elevate.to_dict() if elevate else None,
                "school_exam_48h": school.exam_within_48h,
                "recall_due_count": len(due),
                "requires_replanning": requires_replanning(buffers),
                "load_reduction": lr.to_dict() if lr.active else None,
                "supersedes_plan_id": (
                    str(adapt_from.plan_id) if adapt_from else None
                ),
            },
            occurred_at=clock,
            causation_id=chain_event.event_id,
        )
        plan.last_event_id = plan_event.event_id
        self.registry.put(plan)

        return PlanGenerationResult(
            plan=plan,
            solution=solution,
            elevate_time=elevate,
            due_cards=due,
            school_exam_48h=school.exam_within_48h,
            chain_event_id=chain_event.event_id,
            plan_event_id=plan_event.event_id,
            load_reduction=lr,
        )

    def adapt_plan(
        self,
        previous: LearningPlan,
        **kwargs: Any,
    ) -> PlanGenerationResult:
        """Active → Superceded (old) + new Active version (PlanAdapted)."""
        if previous.state not in (PlanState.ACTIVE, PlanState.FAILED):
            raise PlanValidationError(
                f"can only adapt from Active/Failed, got {previous.state.value}"
            )
        return self.generate_plan(adapt_from=previous, **kwargs)
