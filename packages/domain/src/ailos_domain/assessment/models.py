"""Assessment / QuestionAttempt — DOMAIN_MODEL §2.10/§2.12 + STATE_MACHINES §3.

purpose drives scaffold policy (Blueprint §3.2) and Evidence.validity.assessment_purpose.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from ailos_domain.assessment.errors import AssessmentError


class AssessmentState(StrEnum):
    """STATE_MACHINES §3 Assessment lifecycle."""

    CREATED = "Created"
    STARTED = "Started"
    SUBMITTED = "Submitted"
    EVALUATED = "Evaluated"
    EXPIRED = "Expired"
    DISPUTED = "Disputed"


class AssessmentPurpose(StrEnum):
    """Blueprint §3.2 Formative vs Summative (+ diagnostic / reassessment)."""

    DIAGNOSTIC = "diagnostic"
    FORMATIVE = "formative"
    SUMMATIVE = "summative"
    REASSESSMENT = "reassessment"


class ItemKind(StrEnum):
    """Objective items are rule-graded; open items are Hybrid (§1.1 / §1.3)."""

    MULTIPLE_CHOICE = "multiple_choice"
    FILL_BLANK = "fill_blank"
    OPEN = "open"


# Summative default allowed scaffold = 0 (STATE_MACHINES §3 table + Blueprint §3.2).
DEFAULT_SUMMATIVE_ALLOWED_SCAFFOLD = 0

# Attempt weight factor when summative violates scaffold policy.
SUMMATIVE_SCAFFOLD_VIOLATION_FACTOR = 0.5

CARELESS_RULE_VERSION = "careless:v1"


@dataclass(frozen=True, slots=True)
class AssessmentItem:
    """One scored item in an Assessment item_set."""

    item_id: str
    kind: ItemKind
    knowledge_point_ids: tuple[str, ...]
    competency: str
    # Objective keys: MC → correct option id; fill → accepted answer strings.
    # Open: empty; AI proposal only.
    answer_key: tuple[str, ...] = ()
    # MC options metadata: {"opt_id": {"slip": bool, ...}, ...}
    option_meta: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    max_hint_level: int = 3

    def __post_init__(self) -> None:
        object.__setattr__(self, "knowledge_point_ids", tuple(self.knowledge_point_ids))
        object.__setattr__(self, "answer_key", tuple(self.answer_key))
        object.__setattr__(
            self,
            "option_meta",
            {k: dict(v) for k, v in dict(self.option_meta).items()},
        )
        if not self.item_id:
            raise AssessmentError("item_id must be non-empty")
        if not self.knowledge_point_ids:
            raise AssessmentError("item knowledge_point_ids must be non-empty")
        if self.kind is not ItemKind.OPEN and not self.answer_key:
            raise AssessmentError(f"objective item {self.item_id!r} requires answer_key")
        if self.max_hint_level < 0:
            raise AssessmentError("max_hint_level must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "kind": self.kind.value,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "competency": self.competency,
            "answer_key": list(self.answer_key),
            "option_meta": {k: dict(v) for k, v in self.option_meta.items()},
            "max_hint_level": self.max_hint_level,
        }

    @staticmethod
    def from_mapping(raw: Mapping[str, Any]) -> AssessmentItem:
        """Rebuild an item from AssessmentStarted payload (existing event type)."""
        return AssessmentItem(
            item_id=str(raw["item_id"]),
            kind=ItemKind(str(raw["kind"])),
            knowledge_point_ids=tuple(str(x) for x in (raw.get("knowledge_point_ids") or ())),
            competency=str(raw.get("competency") or "recall"),
            answer_key=tuple(str(x) for x in (raw.get("answer_key") or ())),
            option_meta=dict(raw.get("option_meta") or {}),
            max_hint_level=int(raw.get("max_hint_level") or 3),
        )


@dataclass(frozen=True, slots=True)
class QuestionAttempt:
    """One student attempt on an AssessmentItem — DOMAIN §2.10."""

    attempt_id: UUID
    item_id: str
    response: str
    hint_level: int
    elapsed_ms: int
    is_correct: bool | None
    evidence_type: str | None
    grading_mode: str  # "rule" | "hybrid_proposed"
    scaffold_violation: bool = False
    attempt_weight_factor: float = 1.0
    validity_notes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "validity_notes", dict(self.validity_notes))
        if self.hint_level < 0:
            raise AssessmentError("hint_level must be >= 0")
        if self.elapsed_ms < 0:
            raise AssessmentError("elapsed_ms must be >= 0")
        if not (0.0 < self.attempt_weight_factor <= 1.0):
            raise AssessmentError("attempt_weight_factor must be in (0, 1]")

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_id": str(self.attempt_id),
            "item_id": self.item_id,
            "response": self.response,
            "hint_level": self.hint_level,
            "elapsed_ms": self.elapsed_ms,
            "is_correct": self.is_correct,
            "evidence_type": self.evidence_type,
            "grading_mode": self.grading_mode,
            "scaffold_violation": self.scaffold_violation,
            "attempt_weight_factor": self.attempt_weight_factor,
            "validity_notes": dict(self.validity_notes),
        }


@dataclass(slots=True)
class Assessment:
    """Assessment aggregate — DOMAIN §2.12."""

    assessment_id: UUID
    student_id: UUID
    purpose: AssessmentPurpose
    state: AssessmentState
    items: tuple[AssessmentItem, ...]
    allowed_scaffold: int
    attempts: tuple[QuestionAttempt, ...]
    created_at: datetime
    updated_at: datetime
    last_event_id: UUID
    evidence_ids: tuple[UUID, ...] = ()
    dispute_reason: str | None = None

    def __post_init__(self) -> None:
        self.items = tuple(self.items)
        self.attempts = tuple(self.attempts)
        self.evidence_ids = tuple(self.evidence_ids)
        if not self.items:
            raise AssessmentError("item_set must be non-empty")
        if self.allowed_scaffold < 0:
            raise AssessmentError("allowed_scaffold must be >= 0")
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise AssessmentError("timestamps must be timezone-aware")

    def item_by_id(self, item_id: str) -> AssessmentItem:
        for item in self.items:
            if item.item_id == item_id:
                return item
        raise AssessmentError(f"unknown item_id {item_id!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "assessment_id": str(self.assessment_id),
            "student_id": str(self.student_id),
            "purpose": self.purpose.value,
            "state": self.state.value,
            "allowed_scaffold": self.allowed_scaffold,
            "items": [i.to_dict() for i in self.items],
            "attempts": [a.to_dict() for a in self.attempts],
            "evidence_ids": [str(i) for i in self.evidence_ids],
            "dispute_reason": self.dispute_reason,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_event_id": str(self.last_event_id),
        }

    def with_state(
        self,
        state: AssessmentState,
        *,
        event_id: UUID,
        updated_at: datetime | None = None,
        attempts: Sequence[QuestionAttempt] | None = None,
        evidence_ids: Sequence[UUID] | None = None,
        dispute_reason: str | None = None,
        clear_dispute_reason: bool = False,
    ) -> Assessment:
        return Assessment(
            assessment_id=self.assessment_id,
            student_id=self.student_id,
            purpose=self.purpose,
            state=state,
            items=self.items,
            allowed_scaffold=self.allowed_scaffold,
            attempts=self.attempts if attempts is None else tuple(attempts),
            created_at=self.created_at,
            updated_at=updated_at or datetime.now(UTC),
            last_event_id=event_id,
            evidence_ids=(
                self.evidence_ids if evidence_ids is None else tuple(evidence_ids)
            ),
            dispute_reason=(
                None
                if clear_dispute_reason
                else (
                    self.dispute_reason if dispute_reason is None else dispute_reason
                )
            ),
        )


@dataclass
class AssessmentRegistry:
    _by_id: dict[UUID, Assessment] = field(default_factory=dict)

    def put(self, assessment: Assessment) -> None:
        self._by_id[assessment.assessment_id] = assessment

    def get(self, assessment_id: UUID) -> Assessment | None:
        return self._by_id.get(assessment_id)

    def require(self, assessment_id: UUID) -> Assessment:
        row = self.get(assessment_id)
        if row is None:
            raise AssessmentError(f"unknown assessment_id {assessment_id}")
        return row

    def all(self) -> tuple[Assessment, ...]:
        return tuple(self._by_id.values())


def default_allowed_scaffold(purpose: AssessmentPurpose | str) -> int:
    """STATE_MACHINES §3: summative defaults to 0; formative/diagnostic by design."""
    p = purpose if isinstance(purpose, AssessmentPurpose) else AssessmentPurpose(purpose)
    if p is AssessmentPurpose.SUMMATIVE:
        return DEFAULT_SUMMATIVE_ALLOWED_SCAFFOLD
    # Formative / diagnostic / reassessment: scaffolding allowed (Blueprint §1.4 / §3.3).
    return 3
