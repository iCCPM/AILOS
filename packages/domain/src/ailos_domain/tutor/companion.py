"""Companion dialogue — SendCompanionMessage handler (TP-19 companion slice)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ailos_domain.ai.orchestrator import AIOrchestrator
from ailos_domain.ai.registry import AIRole
from ailos_domain.tutor.errors import TutorError
from ailos_domain.tutor.models import CompanionReply, teaching_message_from_payload


@dataclass
class CompanionService:
    """AI_ARCHITECTURE §2.5 Companion — dialogue only; no Mastery."""

    orch: AIOrchestrator

    def reply(
        self,
        *,
        student_id: UUID,
        text: str,
        occurred_at: datetime | None = None,
        state_diff_snapshot_id: str | None = None,
    ) -> CompanionReply:
        if not text.strip():
            raise TutorError("companion text must be non-empty")
        result = self.orch.interact(
            student_id=student_id,
            role=AIRole.COMPANION.value,
            capability=None,
            prompt={"text": text, "intent": "companion_chat"},
            occurred_at=occurred_at,
            state_diff_snapshot_id=state_diff_snapshot_id,
        )
        payload = (
            dict(result.proposal.payload)
            if result.proposal is not None
            else None
        )
        reply_text = teaching_message_from_payload(payload)
        return CompanionReply(
            interaction_id=result.interaction.interaction_id,
            student_id=student_id,
            text=reply_text or "我在呢。",
            events=result.events,
            rejected=result.rejected,
            reason=result.rejection_reason,
        )
