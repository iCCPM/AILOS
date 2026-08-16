"""Teacher service — text + image teaching; never raises Mastery (TP-19 / T-P5).

Teaching emits AIInteraction events only. Evidence weight table has no teaching
row; this service never proposes or commits Evidence.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.ai.orchestrator import AIOrchestrator
from ailos_domain.ai.registry import AICapability, AIRole
from ailos_domain.tutor.errors import TeachingError
from ailos_domain.tutor.models import TeachingResult, teaching_message_from_payload


@dataclass
class TeacherService:
    """AI_ARCHITECTURE §2.1 Teacher — explanation contact ≠ mastery."""

    orch: AIOrchestrator

    def teach_text(
        self,
        *,
        student_id: UUID,
        knowledge_point_ids: Sequence[str],
        topic: str,
        twin_summary: Mapping[str, Any] | None = None,
        occurred_at: datetime | None = None,
        state_diff_snapshot_id: str | None = None,
    ) -> TeachingResult:
        if not topic.strip():
            raise TeachingError("topic is required for text teaching")
        kps = tuple(str(k) for k in knowledge_point_ids)
        prompt = {
            "topic": topic,
            "knowledge_point_ids": list(kps),
            "twin_summary": dict(twin_summary or {}),
            "intent": "teach_text",
        }
        result = self.orch.interact(
            student_id=student_id,
            role=AIRole.TEACHER.value,
            capability=None,
            prompt=prompt,
            occurred_at=occurred_at,
            state_diff_snapshot_id=state_diff_snapshot_id,
        )
        payload = (
            dict(result.proposal.payload)
            if result.proposal is not None
            else None
        )
        return TeachingResult(
            interaction_id=result.interaction.interaction_id,
            student_id=student_id,
            modality="text",
            message=teaching_message_from_payload(payload),
            knowledge_point_ids=kps,
            disputed=False,
            rejected=result.rejected,
            proposal_id=(
                result.proposal.proposal_id if result.proposal is not None else None
            ),
            events=result.events,
            reason=result.rejection_reason,
        )

    def teach_from_image(
        self,
        *,
        student_id: UUID,
        image_ref: str,
        knowledge_point_ids: Sequence[str] | None = None,
        occurred_at: datetime | None = None,
        state_diff_snapshot_id: str | None = None,
    ) -> TeachingResult:
        """OCR Analysis path — low confidence → Dispute, no commit (TP-18 §2.9)."""
        if not image_ref.strip():
            raise TeachingError("image_ref is required")
        kps = tuple(str(k) for k in (knowledge_point_ids or ()))
        prompt = {
            "image_ref": image_ref,
            "knowledge_point_ids": list(kps),
            "intent": "teach_from_image",
        }
        result = self.orch.interact(
            student_id=student_id,
            role=AIRole.TEACHER.value,
            capability=AICapability.OCR_ANALYSIS.value,
            prompt=prompt,
            use_ocr_image_ref=image_ref,
            occurred_at=occurred_at,
            state_diff_snapshot_id=state_diff_snapshot_id,
        )
        payload = (
            dict(result.proposal.payload)
            if result.proposal is not None
            else None
        )
        msg = teaching_message_from_payload(payload)
        return TeachingResult(
            interaction_id=result.interaction.interaction_id,
            student_id=student_id,
            modality="image",
            message=msg,
            knowledge_point_ids=kps,
            disputed=result.dispute,
            rejected=result.rejected,
            proposal_id=(
                result.proposal.proposal_id if result.proposal is not None else None
            ),
            events=result.events,
            reason=result.rejection_reason,
        )
