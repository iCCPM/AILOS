"""Teacher / Examiner / Companion outcome models (TP-19)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ailos_domain.ai.models import AIProposal, ContentDraftPlaceholder
from ailos_domain.content.models import QuestionProjection
from ailos_domain.events.envelope import EventEnvelope

_VISIBLE_KEYS = ("message", "explanation", "text", "content", "reply")


def _unwrap_json_message_layers(text: str) -> str:
    """Peel ``{"message": "..."}`` layers when models double-encode JSON as text."""
    current = text.strip()
    for _ in range(4):
        if not current or current[0] not in "{[":
            return current
        try:
            loaded = json.loads(current)
        except json.JSONDecodeError:
            return current
        if not isinstance(loaded, Mapping):
            return current
        extracted: str | None = None
        for key in _VISIBLE_KEYS:
            val = loaded.get(key)
            if isinstance(val, str) and val.strip():
                extracted = val.strip()
                break
        if extracted is None:
            replies = loaded.get("replies")
            if isinstance(replies, list) and replies:
                first = replies[0]
                if isinstance(first, Mapping):
                    for key in _VISIBLE_KEYS:
                        val = first.get(key)
                        if isinstance(val, str) and val.strip():
                            extracted = val.strip()
                            break
                elif isinstance(first, str) and first.strip():
                    extracted = first.strip()
        if extracted is None or extracted == current:
            return current
        current = extracted
    return current


def teaching_message_from_payload(payload: Mapping[str, Any] | None) -> str:
    if not payload:
        return ""
    for key in _VISIBLE_KEYS:
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return _unwrap_json_message_layers(val.strip())
    replies = payload.get("replies")
    if isinstance(replies, list) and replies:
        first = replies[0]
        if isinstance(first, Mapping):
            for key in _VISIBLE_KEYS:
                val = first.get(key)
                if isinstance(val, str) and val.strip():
                    return _unwrap_json_message_layers(val.strip())
        elif isinstance(first, str) and first.strip():
            return _unwrap_json_message_layers(first.strip())
    return ""


def assistant_visible_text(raw: Mapping[str, Any] | str | None) -> str:
    """Normalize stored ``raw_output`` / AI payload into chat-visible prose."""
    if raw is None:
        return ""
    if isinstance(raw, Mapping):
        return teaching_message_from_payload(raw)
    if not isinstance(raw, str):
        return ""
    text = raw.strip()
    if not text:
        return ""
    return _unwrap_json_message_layers(text)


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
