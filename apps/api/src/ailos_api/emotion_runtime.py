"""EmotionState runtime for API (TP-24 / TP-25 store wiring)."""

from __future__ import annotations

from ailos_domain.emotion import EmotionService

from ailos_api.event_store import get_event_store

_service: EmotionService | None = None


def get_emotion_service() -> EmotionService:
    global _service
    if _service is None:
        _service = EmotionService(store=get_event_store())
    return _service


def reset_emotion_service() -> None:
    global _service
    _service = None
