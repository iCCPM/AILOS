"""Goal aggregate service — events via TP-03 envelope (EVENT_MODEL §1 Goal catalog)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.goal.achieved import AchievedEvaluation, evaluate_achieved
from ailos_domain.goal.errors import (
    GoalAchievedRejected,
    GoalActivationGateError,
    GoalError,
    GoalSubjectNotEnabledError,
)
from ailos_domain.goal.models import (
    GoalState,
    LearningGoal,
    LearningObjective,
    SubjectTargetProfile,
    normalize_success_criteria,
    success_criteria_present,
)
from ailos_domain.goal.risk import AtRiskNotIndicated, AtRiskRule, evaluate_at_risk
from ailos_domain.goal.state_machine import assert_transition
from ailos_domain.student import Student

# EVENT_MODEL §1 Goal — do not invent names.
EVENT_GOAL_CREATED = "GoalCreated"
EVENT_GOAL_UPDATED = "GoalUpdated"
EVENT_GOAL_ACTIVATED = "GoalActivated"
EVENT_GOAL_PAUSED = "GoalPaused"
EVENT_GOAL_MARKED_AT_RISK = "GoalMarkedAtRisk"
EVENT_GOAL_ACHIEVED = "GoalAchieved"
EVENT_GOAL_ABANDONED = "GoalAbandoned"

GOAL_EVENT_TYPES: frozenset[str] = frozenset(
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


def assert_subjects_enabled(
    student: Student,
    profiles: Sequence[SubjectTargetProfile],
) -> None:
    """AC / T-SCP1: every profile.subject ∈ enabled_subjects. No hard-coded subject ban."""
    if not profiles:
        raise GoalError("subject_target_profiles must be non-empty")
    enabled = student.enabled_subjects
    for profile in profiles:
        if profile.subject not in enabled:
            raise GoalSubjectNotEnabledError(
                f"subject {profile.subject!r} is not in "
                f"enabled_subjects={sorted(enabled)}"
            )


def assert_activation_gates(goal: LearningGoal) -> None:
    """Draft→Active entry triad (STATE_MACHINES §1).

    ``time_policy_ref`` must be non-empty and names a Student TimeProfile
    (``TimeProfile.time_policy_id``). Existence is checked by callers that hold
    the Student aggregate; this gate only enforces the ref is declared.
    """
    if not success_criteria_present(goal.success_criteria):
        raise GoalActivationGateError("success_criteria required for Active")
    if not goal.domain_ids:
        raise GoalActivationGateError("domain_ids (knowledge binding) required for Active")
    ref = goal.time_policy_ref
    if ref is None or not str(ref).strip():
        raise GoalActivationGateError(
            "time_policy_ref required for Active (must reference TimeProfile.time_policy_id)"
        )


@dataclass
class GoalRegistry:
    _by_id: dict[UUID, LearningGoal] = field(default_factory=dict)

    def put(self, goal: LearningGoal) -> None:
        self._by_id[goal.goal_id] = goal

    def get(self, goal_id: UUID) -> LearningGoal | None:
        return self._by_id.get(goal_id)

    def require(self, goal_id: UUID) -> LearningGoal:
        goal = self.get(goal_id)
        if goal is None:
            raise GoalError(f"unknown goal_id {goal_id}")
        return goal

    def all(self) -> tuple[LearningGoal, ...]:
        return tuple(self._by_id.values())


@dataclass
class GoalService:
    """Deterministic Goal writes. Events only through append-only store."""

    store: EventStore
    registry: GoalRegistry = field(default_factory=GoalRegistry)
    producer_context: str = "goal"

    def create(
        self,
        *,
        student: Student,
        title: str,
        success_criteria: str | Mapping[str, Any] | None,
        domain_ids: Sequence[str],
        subject_target_profiles: Sequence[SubjectTargetProfile] | Sequence[Mapping[str, Any]],
        time_policy_ref: str | None = None,
        target_school: str | None = None,
        reference_cutoff: float | None = None,
        deadline: date | None = None,
        objectives: Sequence[LearningObjective] | None = None,
        goal_id: UUID | None = None,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        profiles = _coerce_profiles(subject_target_profiles)
        assert_subjects_enabled(student, profiles)
        gid = goal_id or uuid4()
        now = occurred_at or datetime.now(UTC)
        criteria = normalize_success_criteria(success_criteria)
        objs = tuple(objectives or ())
        for obj in objs:
            if obj.goal_id != gid:
                raise GoalError("objective.goal_id must match goal_id")

        event = EventEnvelope.create(
            event_type=EVENT_GOAL_CREATED,
            student_id=student.student_id,
            producer_context=self.producer_context,
            payload={
                "goal_id": str(gid),
                "state": GoalState.DRAFT.value,
                "title": title,
                "success_criteria": criteria,
                "domain_ids": list(domain_ids),
                "subject_target_profiles": [p.to_dict() for p in profiles],
                "time_policy_ref": time_policy_ref,
                "target_school": target_school,
                "deadline": deadline.isoformat() if deadline else None,
            },
            event_id=uuid4(),
            occurred_at=now,
        )
        self.store.append(event)

        goal = LearningGoal(
            goal_id=gid,
            student_id=student.student_id,
            title=title,
            state=GoalState.DRAFT,
            success_criteria=criteria,
            domain_ids=tuple(domain_ids),
            subject_target_profiles=profiles,
            time_policy_ref=time_policy_ref,
            target_school=target_school,
            reference_cutoff=reference_cutoff,
            deadline=deadline,
            created_at=now,
            updated_at=now,
            last_event_id=event.event_id,
            objectives=objs,
        )
        self.registry.put(goal)
        return goal

    def update(
        self,
        goal_id: UUID,
        *,
        student: Student,
        title: str | None = None,
        success_criteria: str | Mapping[str, Any] | None = None,
        domain_ids: Sequence[str] | None = None,
        subject_target_profiles: (
            Sequence[SubjectTargetProfile] | Sequence[Mapping[str, Any]] | None
        ) = None,
        time_policy_ref: str | None = None,
        clear_time_policy_ref: bool = False,
        target_school: str | None = None,
        clear_target_school: bool = False,
        reference_cutoff: float | None = None,
        clear_reference_cutoff: bool = False,
        deadline: date | None = None,
        clear_deadline: bool = False,
        objectives: Sequence[LearningObjective] | None = None,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        goal = self.registry.require(goal_id)
        if goal.student_id != student.student_id:
            raise GoalError("student_id mismatch")
        if goal.state in (GoalState.ACHIEVED, GoalState.ABANDONED):
            raise GoalError(f"cannot update goal in state {goal.state.value}")

        profiles = (
            _coerce_profiles(subject_target_profiles)
            if subject_target_profiles is not None
            else goal.subject_target_profiles
        )
        assert_subjects_enabled(student, profiles)

        criteria = (
            normalize_success_criteria(success_criteria)
            if success_criteria is not None
            else None
        )
        now = occurred_at or datetime.now(UTC)
        event = EventEnvelope.create(
            event_type=EVENT_GOAL_UPDATED,
            student_id=student.student_id,
            producer_context=self.producer_context,
            payload={"goal_id": str(goal_id)},
            event_id=uuid4(),
            occurred_at=now,
        )
        self.store.append(event)
        updated = goal.replace(
            event_id=event.event_id,
            title=title,
            success_criteria=criteria,
            domain_ids=domain_ids,
            subject_target_profiles=profiles if subject_target_profiles is not None else None,
            time_policy_ref=time_policy_ref,
            clear_time_policy_ref=clear_time_policy_ref,
            target_school=target_school,
            clear_target_school=clear_target_school,
            reference_cutoff=reference_cutoff,
            clear_reference_cutoff=clear_reference_cutoff,
            deadline=deadline,
            clear_deadline=clear_deadline,
            objectives=objectives,
            updated_at=now,
        )
        self.registry.put(updated)
        return updated

    def activate(
        self,
        goal_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        goal = self.registry.require(goal_id)
        self._assert_owner(goal, student)
        assert_subjects_enabled(student, goal.subject_target_profiles)
        assert_activation_gates(goal)
        return self._transition(
            goal,
            GoalState.ACTIVE,
            EVENT_GOAL_ACTIVATED,
            occurred_at=occurred_at,
        )

    def pause(
        self,
        goal_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        goal = self.registry.require(goal_id)
        self._assert_owner(goal, student)
        return self._transition(
            goal,
            GoalState.PAUSED,
            EVENT_GOAL_PAUSED,
            occurred_at=occurred_at,
        )

    def resume(
        self,
        goal_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        """Paused/AtRisk → Active (STATE_MACHINES §1)."""
        goal = self.registry.require(goal_id)
        self._assert_owner(goal, student)
        assert_subjects_enabled(student, goal.subject_target_profiles)
        return self._transition(
            goal,
            GoalState.ACTIVE,
            EVENT_GOAL_ACTIVATED,
            occurred_at=occurred_at,
        )

    def mark_at_risk(
        self,
        goal_id: UUID,
        *,
        student: Student,
        context: Mapping[str, Any] | None = None,
        rule: AtRiskRule | None = None,
        force: bool = False,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        """Active → AtRisk via deterministic risk rule interface (placeholder OK)."""
        goal = self.registry.require(goal_id)
        self._assert_owner(goal, student)
        if not force and not evaluate_at_risk(goal, context, rule=rule):
            raise AtRiskNotIndicated("risk rule did not indicate AtRisk")
        return self._transition(
            goal,
            GoalState.AT_RISK,
            EVENT_GOAL_MARKED_AT_RISK,
            occurred_at=occurred_at,
            extra_payload={"context": dict(context or {})},
        )

    def achieve(
        self,
        goal_id: UUID,
        *,
        student: Student,
        committed_evidence: Sequence[Any],
        mastery_by_kp: Mapping[str, Any],
        all_tasks_completed: bool = False,
        mastery_metric: str | None = None,
        occurred_at: datetime | None = None,
    ) -> tuple[LearningGoal, AchievedEvaluation]:
        goal = self.registry.require(goal_id)
        self._assert_owner(goal, student)
        evaluation = evaluate_achieved(
            goal,
            committed_evidence=committed_evidence,
            mastery_by_kp=mastery_by_kp,
            all_tasks_completed=all_tasks_completed,
            mastery_metric=mastery_metric,
        )
        if not evaluation.may_achieve:
            raise GoalAchievedRejected(
                "Achieved rejected: " + "; ".join(evaluation.reasons)
            )
        updated = self._transition(
            goal,
            GoalState.ACHIEVED,
            EVENT_GOAL_ACHIEVED,
            occurred_at=occurred_at,
            extra_payload={"evaluation": evaluation.to_dict()},
        )
        return updated, evaluation

    def abandon(
        self,
        goal_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningGoal:
        goal = self.registry.require(goal_id)
        self._assert_owner(goal, student)
        return self._transition(
            goal,
            GoalState.ABANDONED,
            EVENT_GOAL_ABANDONED,
            occurred_at=occurred_at,
        )

    def _transition(
        self,
        goal: LearningGoal,
        to_state: GoalState,
        event_type: str,
        *,
        occurred_at: datetime | None,
        extra_payload: Mapping[str, Any] | None = None,
    ) -> LearningGoal:
        assert_transition(goal.state.value, to_state.value)
        now = occurred_at or datetime.now(UTC)
        payload: dict[str, Any] = {
            "goal_id": str(goal.goal_id),
            "from_state": goal.state.value,
            "to_state": to_state.value,
        }
        if extra_payload:
            payload.update(dict(extra_payload))
        event = EventEnvelope.create(
            event_type=event_type,
            student_id=goal.student_id,
            producer_context=self.producer_context,
            payload=payload,
            event_id=uuid4(),
            occurred_at=now,
        )
        self.store.append(event)
        updated = goal.with_state(to_state, event_id=event.event_id, updated_at=now)
        self.registry.put(updated)
        return updated

    @staticmethod
    def _assert_owner(goal: LearningGoal, student: Student) -> None:
        if goal.student_id != student.student_id:
            raise GoalError("student_id mismatch")


def _coerce_profiles(
    profiles: Sequence[SubjectTargetProfile] | Sequence[Mapping[str, Any]],
) -> tuple[SubjectTargetProfile, ...]:
    out: list[SubjectTargetProfile] = []
    for p in profiles:
        if isinstance(p, SubjectTargetProfile):
            out.append(p)
        else:
            out.append(SubjectTargetProfile.from_mapping(p))
    return tuple(out)
