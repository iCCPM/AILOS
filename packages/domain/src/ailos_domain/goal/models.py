"""LearningGoal / LearningObjective — SCHEMA §9b + DOMAIN_MODEL §2.2/§2.3.

Field names align with packages/contracts goal-portrait (TP-00C) and DATABASE_SCHEMA §9b.
``reference_cutoff`` is stored for a future parent view; Phase 1 student UI must not render it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.knowledge.skill import CANONICAL_BLOOM_LEVELS


class GoalState(StrEnum):
    """STATE_MACHINES §1 + SCHEMA §9b check constraint."""

    DRAFT = "Draft"
    ACTIVE = "Active"
    PAUSED = "Paused"
    AT_RISK = "AtRisk"
    ACHIEVED = "Achieved"
    ABANDONED = "Abandoned"


class GoalModelError(ValueError):
    """Invalid Goal / Objective field shape."""


@dataclass(frozen=True, slots=True)
class TopicTarget:
    """One L2 topic target inside a subject profile (contracts TopicTarget)."""

    l2_id: str
    target_bloom_level: str
    target_l4_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.l2_id:
            raise GoalModelError("topic_targets.l2_id must be non-empty")
        if self.target_bloom_level not in CANONICAL_BLOOM_LEVELS:
            raise GoalModelError(
                f"unknown target_bloom_level {self.target_bloom_level!r}"
            )
        object.__setattr__(self, "target_l4_ids", tuple(self.target_l4_ids))

    def to_dict(self) -> dict[str, Any]:
        return {
            "l2_id": self.l2_id,
            "target_bloom_level": self.target_bloom_level,
            "target_l4_ids": list(self.target_l4_ids),
        }

    @staticmethod
    def from_mapping(raw: Mapping[str, Any]) -> TopicTarget:
        l4 = raw.get("target_l4_ids") or ()
        return TopicTarget(
            l2_id=str(raw["l2_id"]),
            target_bloom_level=str(raw["target_bloom_level"]),
            target_l4_ids=tuple(str(x) for x in l4),
        )


@dataclass(frozen=True, slots=True)
class SubjectTargetProfile:
    """Per-subject goal profile (contracts SubjectTargetProfile)."""

    subject: str
    topic_targets: tuple[TopicTarget, ...]

    def __post_init__(self) -> None:
        if not self.subject:
            raise GoalModelError("subject_target_profiles.subject must be non-empty")
        object.__setattr__(self, "topic_targets", tuple(self.topic_targets))

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "topic_targets": [t.to_dict() for t in self.topic_targets],
        }

    @staticmethod
    def from_mapping(raw: Mapping[str, Any]) -> SubjectTargetProfile:
        topics = raw.get("topic_targets") or ()
        return SubjectTargetProfile(
            subject=str(raw["subject"]),
            topic_targets=tuple(TopicTarget.from_mapping(t) for t in topics),
        )


def normalize_success_criteria(value: str | Mapping[str, Any] | None) -> dict[str, Any]:
    """SCHEMA jsonb; contracts portrait may pass a plain string description."""
    if value is None:
        return {}
    if isinstance(value, str):
        text = value.strip()
        return {"description": text} if text else {}
    return dict(value)


def success_criteria_present(criteria: Mapping[str, Any]) -> bool:
    """Draft→Active gate: non-empty success standard."""
    if not criteria:
        return False
    desc = criteria.get("description")
    if isinstance(desc, str) and desc.strip():
        return True
    # Structured criteria without description still count if other keys exist.
    return any(v not in (None, "", (), [], {}) for v in criteria.values())


@dataclass(frozen=True, slots=True)
class LearningObjective:
    """Goal slice — SCHEMA learning_objective + DOMAIN §2.3."""

    objective_id: UUID
    goal_id: UUID
    knowledge_point_ids: tuple[str, ...]
    competency_targets: Mapping[str, Any]
    mastery_threshold: float
    require_transfer: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "knowledge_point_ids", tuple(self.knowledge_point_ids))
        object.__setattr__(self, "competency_targets", dict(self.competency_targets))
        if not self.knowledge_point_ids:
            raise GoalModelError("knowledge_point_ids must be non-empty")
        if not (0.0 <= self.mastery_threshold <= 1.0):
            raise GoalModelError(
                f"mastery_threshold must be in [0, 1], got {self.mastery_threshold!r}"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "objective_id": str(self.objective_id),
            "goal_id": str(self.goal_id),
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "competency_targets": dict(self.competency_targets),
            "mastery_threshold": self.mastery_threshold,
            "require_transfer": self.require_transfer,
        }

    @staticmethod
    def create(
        *,
        goal_id: UUID,
        knowledge_point_ids: Sequence[str],
        competency_targets: Mapping[str, Any] | None = None,
        mastery_threshold: float,
        require_transfer: bool = False,
        objective_id: UUID | None = None,
    ) -> LearningObjective:
        return LearningObjective(
            objective_id=objective_id or uuid4(),
            goal_id=goal_id,
            knowledge_point_ids=tuple(knowledge_point_ids),
            competency_targets=dict(competency_targets or {}),
            mastery_threshold=mastery_threshold,
            require_transfer=require_transfer,
        )


@dataclass(slots=True)
class LearningGoal:
    """Goal aggregate root — SCHEMA §9b fields."""

    goal_id: UUID
    student_id: UUID
    title: str
    state: GoalState
    success_criteria: dict[str, Any]
    domain_ids: tuple[str, ...]
    subject_target_profiles: tuple[SubjectTargetProfile, ...]
    time_policy_ref: str | None
    target_school: str | None
    reference_cutoff: float | None
    deadline: date | None
    created_at: datetime
    updated_at: datetime
    last_event_id: UUID
    objectives: tuple[LearningObjective, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        self.domain_ids = tuple(self.domain_ids)
        self.subject_target_profiles = tuple(self.subject_target_profiles)
        self.objectives = tuple(self.objectives)
        self.success_criteria = dict(self.success_criteria)
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise GoalModelError("timestamps must be timezone-aware")
        if not self.title.strip():
            raise GoalModelError("title must be non-empty")

    @property
    def subjects(self) -> frozenset[str]:
        return frozenset(p.subject for p in self.subject_target_profiles)

    def to_schema_dict(self) -> dict[str, Any]:
        """DATABASE_SCHEMA §9b learning_goal shape (+ objectives nested)."""
        return {
            "goal_id": str(self.goal_id),
            "student_id": str(self.student_id),
            "title": self.title,
            "state": self.state.value,
            "success_criteria": dict(self.success_criteria),
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "domain_ids": list(self.domain_ids),
            "time_policy_ref": self.time_policy_ref,
            "target_school": self.target_school,
            "reference_cutoff": self.reference_cutoff,
            "subject_target_profiles": [p.to_dict() for p in self.subject_target_profiles],
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_event_id": str(self.last_event_id),
            "objectives": [o.to_dict() for o in self.objectives],
        }

    def to_portrait_goal_dict(self) -> dict[str, Any]:
        """contracts LearningGoal — no ``state``; success_criteria as string description."""
        desc = self.success_criteria.get("description")
        if not isinstance(desc, str):
            desc = ""
        return {
            "goal_id": str(self.goal_id),
            "student_id": str(self.student_id),
            "title": self.title,
            "success_criteria": desc,
            "deadline": (
                datetime(self.deadline.year, self.deadline.month, self.deadline.day, tzinfo=UTC)
                .isoformat()
                .replace("+00:00", "Z")
                if self.deadline
                else None
            ),
            "domain_ids": list(self.domain_ids),
            "time_policy_ref": self.time_policy_ref,
            "target_school": self.target_school or "",
            "reference_cutoff": self.reference_cutoff,
            "subject_target_profiles": [p.to_dict() for p in self.subject_target_profiles],
        }

    def with_state(
        self,
        state: GoalState,
        *,
        event_id: UUID,
        updated_at: datetime | None = None,
    ) -> LearningGoal:
        return LearningGoal(
            goal_id=self.goal_id,
            student_id=self.student_id,
            title=self.title,
            state=state,
            success_criteria=dict(self.success_criteria),
            domain_ids=self.domain_ids,
            subject_target_profiles=self.subject_target_profiles,
            time_policy_ref=self.time_policy_ref,
            target_school=self.target_school,
            reference_cutoff=self.reference_cutoff,
            deadline=self.deadline,
            created_at=self.created_at,
            updated_at=updated_at or datetime.now(UTC),
            last_event_id=event_id,
            objectives=self.objectives,
        )

    def replace(
        self,
        *,
        event_id: UUID,
        title: str | None = None,
        success_criteria: Mapping[str, Any] | None = None,
        domain_ids: Sequence[str] | None = None,
        subject_target_profiles: Sequence[SubjectTargetProfile] | None = None,
        time_policy_ref: str | None = None,
        clear_time_policy_ref: bool = False,
        target_school: str | None = None,
        clear_target_school: bool = False,
        reference_cutoff: float | None = None,
        clear_reference_cutoff: bool = False,
        deadline: date | None = None,
        clear_deadline: bool = False,
        objectives: Sequence[LearningObjective] | None = None,
        updated_at: datetime | None = None,
    ) -> LearningGoal:
        return LearningGoal(
            goal_id=self.goal_id,
            student_id=self.student_id,
            title=self.title if title is None else title,
            state=self.state,
            success_criteria=(
                dict(self.success_criteria)
                if success_criteria is None
                else dict(success_criteria)
            ),
            domain_ids=self.domain_ids if domain_ids is None else tuple(domain_ids),
            subject_target_profiles=(
                self.subject_target_profiles
                if subject_target_profiles is None
                else tuple(subject_target_profiles)
            ),
            time_policy_ref=(
                None
                if clear_time_policy_ref
                else (self.time_policy_ref if time_policy_ref is None else time_policy_ref)
            ),
            target_school=(
                None
                if clear_target_school
                else (self.target_school if target_school is None else target_school)
            ),
            reference_cutoff=(
                None
                if clear_reference_cutoff
                else (
                    self.reference_cutoff
                    if reference_cutoff is None
                    else reference_cutoff
                )
            ),
            deadline=(
                None
                if clear_deadline
                else (self.deadline if deadline is None else deadline)
            ),
            created_at=self.created_at,
            updated_at=updated_at or datetime.now(UTC),
            last_event_id=event_id,
            objectives=self.objectives if objectives is None else tuple(objectives),
        )
