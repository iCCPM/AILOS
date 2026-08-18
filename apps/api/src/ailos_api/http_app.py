"""Minimal FastAPI app — Companion / Teacher / Examiner / Content / Emotion / Twin HTTP.

Wiring decision (TASK_PACKAGES TP-00B §接线裁决): first page-consuming write TP
ships FastAPI routes + companion mock→API replacement.
TP-21/26: Content sources + progress + discovery (采集控制台).
TP-24: EmotionState query + behavior/hybrid commands (Twin / map anxiety).
TP-20: Twin panel / Today / Knowledge map queries + StartNextAction (CCPM Next Action).
TP-22: Mistake book query + OpenMistake (OCR / 错题闭环).
TP-23: School Context + CaptureMistakePhoto + image upload pipeline.
TP-25: Postgres schema migrate-on-startup when AILOS_DATABASE_URL is set.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from ailos_domain.fixtures import STUDENT_A_ID
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ailos_api import health
from ailos_api.application.commands import CommandRejected, dispatch_command
from ailos_api.content_runtime import get_content_engine, reset_content_engine
from ailos_api.db import apply_migrations
from ailos_api.emotion_runtime import get_emotion_service, reset_emotion_service
from ailos_api.event_store import database_url
from ailos_api.mistake_runtime import get_mistake_runtime, reset_mistake_runtime
from ailos_api.school_runtime import get_school_runtime, reset_school_runtime
from ailos_api.tutor_runtime import get_tutor_runtime, reset_tutor_runtime
from ailos_api.twin_runtime import get_twin_runtime, reset_twin_runtime
from ailos_api.uploads import store_image_from_payload


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Migrate → TP-37 hydrate/replay → TP-27 crawl loop."""
    dsn = database_url()
    skip = os.environ.get("AILOS_SKIP_MIGRATE", "").strip() in {"1", "true", "yes"}
    if dsn and not skip:
        apply_migrations(dsn)
    if dsn:
        from ailos_api.bootstrap import bootstrap_on_startup

        bootstrap_on_startup(dsn=dsn)
    from ailos_api.crawl_loop import start_crawl_loop, stop_crawl_loop

    start_crawl_loop()
    try:
        yield
    finally:
        await stop_crawl_loop()


def create_app() -> FastAPI:
    from ailos_api.bootstrap import cors_allow_origins

    app = FastAPI(title="AILOS API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_allow_origins(),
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

    @app.get("/queries/mistake-book")
    def mistake_book(student_id: str | None = None) -> dict[str, Any]:
        """MistakeBookQuery — DATABASE_SCHEMA §7 Mistake fields."""
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return get_mistake_runtime().mistake_book_query(sid)

    @app.get("/queries/school-context")
    def school_context(student_id: str | None = None) -> dict[str, Any]:
        """SchoolContextQuery — calendar / exam_schedule / homework / priority."""
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return get_school_runtime().school_context_query(sid)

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

    @app.get("/queries/question-bank")
    def question_bank(
        inventory_status: str | None = None,
        l1_id: str | None = None,
        l2_id: str | None = None,
        l3_id: str | None = None,
        l4_id: str | None = None,
        item_kind: str | None = None,
        source_layer: str | None = None,
        difficulty_band: str | None = None,
        subject: str | None = None,
        q: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> dict[str, Any]:
        """QuestionBankQuery — Settings「题库」browse/filter (content_item + KP)."""
        engine = get_content_engine()
        return engine.question_bank(
            inventory_status=inventory_status or None,
            l1_id=l1_id or None,
            l2_id=l2_id or None,
            l3_id=l3_id or None,
            l4_id=l4_id or None,
            item_kind=item_kind or None,
            source_layer=source_layer or None,
            difficulty_band=difficulty_band or None,
            subject=subject or None,
            q=q or None,
            limit=max(1, min(limit, 500)),
            offset=max(0, offset),
        )

    @app.get("/queries/site-discovery")
    def site_discovery() -> dict[str, Any]:
        """SiteDiscoveryQuery — discovery buffer only (not site_source)."""
        return get_content_engine().site_discovery_query()

    @app.get("/queries/crawl-scheduler")
    def crawl_scheduler() -> dict[str, Any]:
        """CrawlSchedulerQuery — TP-27 asyncio loop status for console."""
        from ailos_api.crawl_loop import get_crawl_loop_state

        return {"scheduler": get_crawl_loop_state().to_dict()}

    @app.get("/queries/emotion-state")
    def emotion_state(student_id: str | None = None) -> dict[str, Any]:
        """EmotionStateQuery — emotion_state keys match DATABASE_SCHEMA §8."""
        svc = get_emotion_service()
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        state = svc.get_or_init(sid)
        return {"emotion_state": state.to_dict()}

    @app.get("/queries/twin-panel")
    def twin_panel(student_id: str | None = None) -> dict[str, Any]:
        """TwinPanelQuery — Drum / buffers / emotion / mastery / goal portrait."""
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return get_twin_runtime().twin_panel_query(sid)

    @app.get("/queries/today-view")
    def today_view(student_id: str | None = None) -> dict[str, Any]:
        """TodayViewQuery — Next Action from CCPM + twin / emotion / today extras."""
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return get_twin_runtime().today_view_query(sid)

    @app.get("/queries/trial-loop")
    def trial_loop(student_id: str | None = None) -> dict[str, Any]:
        """TP-41 — Goal/Attempt/Evidence/Mastery/Plan loop query for restart checks."""
        del student_id
        from ailos_api.learning_loop_runtime import get_learning_loop

        return get_learning_loop().loop_query()

    @app.get("/queries/knowledge-map")
    def knowledge_map(student_id: str | None = None) -> dict[str, Any]:
        """KnowledgeMapQuery — graph + mastery + goal portrait (contracts fields)."""
        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return get_twin_runtime().knowledge_map_full_query(sid)

    @app.get("/queries/app-settings")
    def app_settings(student_id: str | None = None) -> dict[str, Any]:
        """AppSettingsQuery — TP-28 settings center (infra config, not Evidence)."""
        from ailos_api.settings_runtime import get_settings_runtime

        sid = UUID(student_id) if student_id else STUDENT_A_ID
        return get_settings_runtime().app_settings_query(sid)

    @app.get("/queries/student-profile-options")
    def student_profile_options() -> dict[str, Any]:
        """TP-36 StudentProfileOptionsQuery — locked enum options for 学生档案."""
        from ailos_api.settings_runtime import get_settings_runtime

        return get_settings_runtime().student_profile_options_query()

    @app.post("/uploads/images")
    def upload_image(payload: dict[str, Any]) -> dict[str, Any]:
        """TP-23: store image (JSON base64); return image_ref for OCR / homework."""
        try:
            image_ref = store_image_from_payload(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"image_ref": image_ref}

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

    @app.post("/test/reset-twin")
    def reset_twin() -> dict[str, str]:
        """Test-only reset of in-memory twin runtime."""
        reset_twin_runtime()
        return {"status": "ok"}

    @app.post("/test/reset-mistake")
    def reset_mistake() -> dict[str, str]:
        """Test-only reset of in-memory mistake runtime."""
        reset_mistake_runtime()
        return {"status": "ok"}

    @app.post("/test/reset-school")
    def reset_school() -> dict[str, str]:
        """Test-only reset of in-memory school runtime."""
        reset_school_runtime()
        return {"status": "ok"}

    @app.post("/test/reset-settings")
    def reset_settings() -> dict[str, str]:
        """Test-only reset of settings + planning policy + tutor router."""
        from ailos_api.settings_runtime import reset_settings_runtime

        reset_settings_runtime()
        reset_tutor_runtime()
        return {"status": "ok"}

    return app


app = create_app()
