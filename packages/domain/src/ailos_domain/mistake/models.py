"""Mistake aggregate — DOMAIN_MODEL §2.11 + DATABASE_SCHEMA §7 + STATE_MACHINES §4."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.mistake.errors import MistakeError
from ailos_domain.mistake.taxonomy import ErrorType, RootFamily


class MistakeState(StrEnum):
    """STATE_MACHINES §4 Mistake lifecycle."""

    DETECTED = "Detected"
    OCR_DONE = "OcrDone"
    CLASSIFIED = "Classified"
    DISPUTED = "Disputed"
    VARIANT_SCHEDULED = "VariantScheduled"
    REASSESSED = "Reassessed"
    RESOLVED = "Resolved"
    RECURRING = "Recurring"


@dataclass(frozen=True, slots=True)
class RootFamilyAudit:
    """Audit when AI/student overrides derived root_family (MISTAKE_ENGINE §2)."""

    derived: str
    committed: str
    overridden: bool
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "derived": self.derived,
            "committed": self.committed,
            "overridden": self.overridden,
            "note": self.note,
        }


@dataclass(slots=True)
class Mistake:
    """Mistake instance — must close via reassessment (铁律 7)."""

    mistake_id: UUID
    student_id: UUID
    state: MistakeState
    created_at: datetime
    updated_at: datetime
    last_event_id: UUID
    source_attempt_id: UUID | None = None
    image_ref: str | None = None
    ocr_text: str | None = None
    error_type: ErrorType | None = None
    root_family: RootFamily | None = None
    kp_ids: tuple[str, ...] = ()
    pattern_id: UUID | None = None
    variant_question_id: UUID | None = None
    incomplete_tag: bool = False
    misconception_note: str | None = None
    classify_confidence: float | None = None
    root_family_audit: RootFamilyAudit | None = None
    # Recurring bookkeeping
    resolved_at: datetime | None = None
    recurring_count: int = 0
    open_recurring: bool = False
    # Mastery-verification FSRS card key pieces
    competency: str = "recall"  # FSRS mastery-verification axis (TP-08 default)
    # Evidence ids contributing to resolve gate
    evidence_ids: tuple[UUID, ...] = ()
    # Favorite/bookmark without lifecycle — never implies Resolved
    bookmarked: bool = False
    dispute_reason: str | None = None
    # Proposed (Hybrid) classification awaiting deterministic commit
    pending_proposal: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        self.kp_ids = tuple(self.kp_ids)
        self.evidence_ids = tuple(self.evidence_ids)
        if self.pending_proposal is not None:
            self.pending_proposal = dict(self.pending_proposal)
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise MistakeError("timestamps must be timezone-aware")
        if self.recurring_count < 0:
            raise MistakeError("recurring_count must be >= 0")

    @property
    def primary_l4_id(self) -> str | None:
        return self.kp_ids[0] if self.kp_ids else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.mistake_id),
            "student_id": str(self.student_id),
            "source_attempt_id": (
                str(self.source_attempt_id) if self.source_attempt_id else None
            ),
            "image_ref": self.image_ref,
            "ocr_text": self.ocr_text,
            "error_type": self.error_type.value if self.error_type else None,
            "root_family": self.root_family.value if self.root_family else None,
            "kp_ids": list(self.kp_ids) if self.kp_ids else None,
            "state": self.state.value,
            "pattern_id": str(self.pattern_id) if self.pattern_id else None,
            "variant_question_id": (
                str(self.variant_question_id) if self.variant_question_id else None
            ),
            "last_event_id": str(self.last_event_id),
            "incomplete_tag": self.incomplete_tag,
            "misconception_note": self.misconception_note,
            "classify_confidence": self.classify_confidence,
            "root_family_audit": (
                self.root_family_audit.to_dict() if self.root_family_audit else None
            ),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "recurring_count": self.recurring_count,
            "open_recurring": self.open_recurring,
            "competency": self.competency,
            "evidence_ids": [str(i) for i in self.evidence_ids],
            "bookmarked": self.bookmarked,
            "dispute_reason": self.dispute_reason,
            "pending_proposal": (
                dict(self.pending_proposal) if self.pending_proposal else None
            ),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    def with_updates(
        self,
        *,
        state: MistakeState | None = None,
        event_id: UUID | None = None,
        updated_at: datetime | None = None,
        ocr_text: str | None = None,
        set_ocr_text: bool = False,
        error_type: ErrorType | None = None,
        root_family: RootFamily | None = None,
        kp_ids: Sequence[str] | None = None,
        incomplete_tag: bool | None = None,
        misconception_note: str | None = None,
        classify_confidence: float | None = None,
        root_family_audit: RootFamilyAudit | None = None,
        resolved_at: datetime | None = None,
        set_resolved_at: bool = False,
        recurring_count: int | None = None,
        open_recurring: bool | None = None,
        evidence_ids: Sequence[UUID] | None = None,
        bookmarked: bool | None = None,
        dispute_reason: str | None = None,
        clear_dispute_reason: bool = False,
        pending_proposal: Mapping[str, Any] | None = None,
        clear_pending_proposal: bool = False,
        competency: str | None = None,
        pattern_id: UUID | None = None,
        variant_question_id: UUID | None = None,
        set_variant_question_id: bool = False,
    ) -> Mistake:
        return Mistake(
            mistake_id=self.mistake_id,
            student_id=self.student_id,
            state=state if state is not None else self.state,
            created_at=self.created_at,
            updated_at=updated_at or datetime.now(UTC),
            last_event_id=event_id if event_id is not None else self.last_event_id,
            source_attempt_id=self.source_attempt_id,
            image_ref=self.image_ref,
            ocr_text=ocr_text if set_ocr_text else self.ocr_text,
            error_type=error_type if error_type is not None else self.error_type,
            root_family=root_family if root_family is not None else self.root_family,
            kp_ids=tuple(kp_ids) if kp_ids is not None else self.kp_ids,
            pattern_id=pattern_id if pattern_id is not None else self.pattern_id,
            variant_question_id=(
                variant_question_id
                if set_variant_question_id
                else self.variant_question_id
            ),
            incomplete_tag=(
                incomplete_tag if incomplete_tag is not None else self.incomplete_tag
            ),
            misconception_note=(
                misconception_note
                if misconception_note is not None
                else self.misconception_note
            ),
            classify_confidence=(
                classify_confidence
                if classify_confidence is not None
                else self.classify_confidence
            ),
            root_family_audit=(
                root_family_audit
                if root_family_audit is not None
                else self.root_family_audit
            ),
            resolved_at=(
                resolved_at if set_resolved_at else self.resolved_at
            ),
            recurring_count=(
                recurring_count if recurring_count is not None else self.recurring_count
            ),
            open_recurring=(
                open_recurring if open_recurring is not None else self.open_recurring
            ),
            competency=competency if competency is not None else self.competency,
            evidence_ids=(
                tuple(evidence_ids) if evidence_ids is not None else self.evidence_ids
            ),
            bookmarked=bookmarked if bookmarked is not None else self.bookmarked,
            dispute_reason=(
                None
                if clear_dispute_reason
                else (
                    dispute_reason
                    if dispute_reason is not None
                    else self.dispute_reason
                )
            ),
            pending_proposal=(
                None
                if clear_pending_proposal
                else (
                    dict(pending_proposal)
                    if pending_proposal is not None
                    else self.pending_proposal
                )
            ),
        )


@dataclass
class MistakeRegistry:
    _by_id: dict[UUID, Mistake] = field(default_factory=dict)

    def put(self, mistake: Mistake) -> None:
        self._by_id[mistake.mistake_id] = mistake

    def get(self, mistake_id: UUID) -> Mistake | None:
        return self._by_id.get(mistake_id)

    def require(self, mistake_id: UUID) -> Mistake:
        row = self.get(mistake_id)
        if row is None:
            raise MistakeError(f"unknown mistake_id {mistake_id}")
        return row

    def all(self) -> tuple[Mistake, ...]:
        return tuple(self._by_id.values())

    def for_student(self, student_id: UUID) -> tuple[Mistake, ...]:
        return tuple(m for m in self._by_id.values() if m.student_id == student_id)


def new_mistake_id() -> UUID:
    return uuid4()
