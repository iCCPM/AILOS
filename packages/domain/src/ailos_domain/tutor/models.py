"""Teacher / Examiner / Companion outcome models (TP-19)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ailos_domain.ai.models import AIProposal, ContentDraftPlaceholder
from ailos_domain.content.models import QuestionProjection
from ailos_domain.events.envelope import EventEnvelope


@dataclass(frozen=True, slots=True)
class TeachingResult:
    """One teaching turn — events only; never Evidence / Mastery."""

    interaction_id: UUID
    student_id: UUID
    modality: str  # "text" | "image"
    message: str
    knowledge_point_ids: tuple[str, ...]
    disputed: bool
    rejected: bool
    proposal_id: UUID | None
    events: tuple[EventEnvelope, ...]
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "interaction_id": str(self.interaction_id),
            "student_id": str(self.student_id),
            "modality": self.modality,
            "message": self.message,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "disputed": self.disputed,
            "rejected": self.rejected,
            "proposal_id": str(self.proposal_id) if self.proposal_id else None,
            "reason": self.reason,
            "mastery_touched": False,
            "evidence_created": False,
        }


@dataclass(frozen=True, slots=True)
class ExaminerResult:
    """Published QuestionProjection selection or AI Generating draft (parked)."""

    student_id: UUID
    source: str  # "bank" | "ai_draft" — "bank" means Content Engine published hit
    question: QuestionProjection | None
    draft: ContentDraftPlaceholder | None
    proposal: AIProposal | None
    committed: bool
    events: tuple[EventEnvelope, ...]
    rejected: bool = False
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": str(self.student_id),
            "source": self.source,
            "question": self.question.to_dict() if self.question else None,
            "draft": self.draft.to_dict() if self.draft else None,
            "proposal_id": str(self.proposal.proposal_id) if self.proposal else None,
            "proposal_status": self.proposal.status if self.proposal else None,
            "committed": self.committed,
            "rejected": self.rejected,
            "reason": self.reason,
            "published": self.source == "bank",
            "counts_as_evidence": False,
        }


@dataclass(frozen=True, slots=True)
class CompanionReply:
    """Companion-role dialogue reply for SendCompanionMessage."""

    interaction_id: UUID
    student_id: UUID
    text: str
    events: tuple[EventEnvelope, ...]
    rejected: bool = False
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "interaction_id": str(self.interaction_id),
            "student_id": str(self.student_id),
            "text": self.text,
            "role": "Companion",
            "rejected": self.rejected,
            "reason": self.reason,
            "mastery_touched": False,
        }


def teaching_message_from_payload(payload: Mapping[str, Any] | None) -> str:
    if not payload:
        return ""
    for key in ("message", "explanation", "text"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""
