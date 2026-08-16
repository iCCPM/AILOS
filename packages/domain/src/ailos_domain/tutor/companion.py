"""Companion dialogue — SendCompanionMessage handler (TP-19 companion slice).

Multi-turn memory: recent Companion interactions are loaded from the event store
and passed as ``prompt.history`` so the model sees prior user/assistant turns.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.ai.orchestrator import AIOrchestrator
from ailos_domain.ai.registry import AIRole
from ailos_domain.tutor.errors import TutorError
from ailos_domain.tutor.models import CompanionReply, assistant_visible_text

# Bounded context window — pairs of user/assistant ≈ turns.
_MAX_HISTORY_MESSAGES = 16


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
        history = self._load_dialogue_history(student_id)
        result = self.orch.interact(
            student_id=student_id,
            role=AIRole.COMPANION.value,
            capability=None,
            prompt={
                "text": text,
                "intent": "companion_chat",
                "history": history,
            },
            occurred_at=occurred_at,
            state_diff_snapshot_id=state_diff_snapshot_id,
        )
        payload = (
            dict(result.proposal.payload)
            if result.proposal is not None
            else None
        )
        if not payload and result.interaction.raw_output is not None:
            raw = result.interaction.raw_output
            if isinstance(raw, dict):
                payload = dict(raw)
            elif isinstance(raw, str):
                payload = {"message": raw}
        reply_text = assistant_visible_text(payload)
        if not reply_text and result.interaction.raw_output is not None:
            reply_text = assistant_visible_text(result.interaction.raw_output)
        if not reply_text:
            if result.rejected and result.rejection_reason:
                reply_text = (
                    f"（模型回复未通过校验：{result.rejection_reason}。"
                    "请检查「大模型」档案与 AI 路由是否指向可用配置。）"
                )
            else:
                reply_text = "我在呢。"
        return CompanionReply(
            interaction_id=result.interaction.interaction_id,
            student_id=student_id,
            text=reply_text,
            events=result.events,
            rejected=result.rejected,
            reason=result.rejection_reason,
        )

    def _load_dialogue_history(
        self, student_id: UUID, *, limit: int = _MAX_HISTORY_MESSAGES
    ) -> list[dict[str, str]]:
        """Rebuild prior turns from AIInteractionCreated (current turn not included)."""
        turns: list[dict[str, str]] = []
        for event in self.orch.store.list_for_student(student_id):
            if event.event_type != "AIInteractionCreated":
                continue
            payload = event.payload if isinstance(event.payload, Mapping) else {}
            role = str(payload.get("role") or "")
            if role and role != AIRole.COMPANION.value:
                continue
            prompt = payload.get("prompt")
            user_text = ""
            if isinstance(prompt, Mapping):
                raw_user = prompt.get("text")
                if isinstance(raw_user, str) and raw_user.strip():
                    user_text = raw_user.strip()
            if user_text:
                turns.append({"role": "user", "content": user_text})

            raw_out: Any = payload.get("raw_output")
            if raw_out is None:
                raw_out = payload.get("ai_raw")
            asst = assistant_visible_text(raw_out)
            if asst:
                turns.append({"role": "assistant", "content": asst})
        if limit <= 0:
            return turns
        return turns[-limit:]
