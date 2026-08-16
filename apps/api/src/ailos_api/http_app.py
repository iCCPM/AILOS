"""Minimal FastAPI app — Companion / Teacher / Examiner / Content / Emotion HTTP.

Wiring decision (TASK_PACKAGES TP-00B §接线裁决): first page-consuming write TP
ships FastAPI routes + companion mock→API replacement.
TP-21/26: Content sources + progress + discovery (采集控制台).
TP-24: EmotionState query + behavior/hybrid commands (Twin / map anxiety).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from ailos_domain.fixtures import STUDENT_A_ID
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ailos_api import health
from ailos_api.application.commands import CommandRejected, dispatch_command
from ailos_api.content_runtime import get_content_engine, reset_content_engine
from ailos_api.emotion_runtime import get_emotion_service, reset_emotion_service
from ailos_api.tutor_runtime import get_tutor_runtime, reset_tutor_runtime


def create_app() -> FastAPI:
    app = FastAPI(title="AILOS API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health_route() -> dict[str, str]:
        return health()

    @app.get("/queries/companion-chat")
    def companion_chat(student_id: str | None = None) -> dict[str, Any]:
        """CompanionChatQuery — field names match packages/contracts."""
        runtime = get_tutor_runtime()
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return runtime.companion_chat_query(sid)

    @app.get("/queries/content-sources")
    def content_sources() -> dict[str, Any]:
        """ContentSourcesQuery — site registry + crawl_policy + idle windows."""
        engine = get_content_engine()
        return {
            "site_sources": [s.to_dict() for s in engine.list_site_sources()],
            "crawl_policy": engine.policy.to_dict(),
            "idle_windows": [w.to_dict() for w in engine.idle_windows],
        }

    @app.get("/queries/content-progress")
    def content_progress(recent_n: int = 20) -> dict[str, Any]:
        """ContentProgressQuery — aggregates content_item + crawl_fetch_log."""
        engine = get_content_engine()
        return engine.content_progress(recent_n=max(0, recent_n))

    @app.get("/queries/site-discovery")
    def site_discovery() -> dict[str, Any]:
        """SiteDiscoveryQuery — discovery buffer only (not site_source)."""
        return get_content_engine().site_discovery_query()

    @app.get("/queries/emotion-state")
    def emotion_state(student_id: str | None = None) -> dict[str, Any]:
        """EmotionStateQuery — emotion_state keys match DATABASE_SCHEMA §8."""
        svc = get_emotion_service()
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        state = svc.get_or_init(sid)
        return {"emotion_state": state.to_dict()}

    @app.post("/commands")
    def post_command(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            result = dispatch_command(payload)
        except CommandRejected as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return result.to_dict() if hasattr(result, "to_dict") else dict(result)

    @app.post("/test/reset-tutor")
    def reset_tutor() -> dict[str, str]:
        """Test-only reset of in-memory tutor runtime."""
        reset_tutor_runtime()
        return {"status": "ok"}

    @app.post("/test/reset-content")
    def reset_content() -> dict[str, str]:
        """Test-only reset of in-memory content engine."""
        reset_content_engine()
        return {"status": "ok"}

    @app.post("/test/reset-emotion")
    def reset_emotion() -> dict[str, str]:
        """Test-only reset of in-memory emotion service."""
        reset_emotion_service()
        return {"status": "ok"}

    return app


app = create_app()
