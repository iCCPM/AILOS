"""In-memory EmotionState runtime for API (TP-24)."""

from __future__ import annotations

from ailos_domain.emotion import EmotionService
from ailos_domain.events import InMemoryEventStore

_service: EmotionService | None = None


def get_emotion_service() -> EmotionService:
    global _service
    if _service is None:
        _service = EmotionService(store=InMemoryEventStore())
    return _service


def reset_emotion_service() -> None:
    global _service
    _service = None
