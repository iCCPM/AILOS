"""Smart extract orchestration — BrowserUse agent → IngestContentPaste path (TP-34).

LLM only proposes; items land as ``ingested`` via ``ContentEngine.ingest_paste``.
QA / Review remain the sole path to ``published`` (iron rule #2).
"""

from __future__ import annotations

import os
from typing import Any
from uuid import UUID

from ailos_domain.content import SourceLayer
from ailos_domain.content.errors import SiteSourceError

from ailos_api.browser_use_agent import (
    BrowserUseExtractionAgent,
    ExtractedQuestion,
    LiveBrowserUseRunner,
    MockBrowserRunner,
    pick_flash_profile,
)
from ailos_api.content_runtime import get_content_engine
from ailos_api.crawl_loop import note_console_error
from ailos_api.settings_runtime import get_settings_runtime

_LAST_SUMMARY: dict[str, Any] | None = None
_AGENT_OVERRIDE: BrowserUseExtractionAgent | None = None


def set_smart_extract_agent_override(agent: BrowserUseExtractionAgent | None) -> None:
    """Tests inject a mock agent — never touches Playwright."""
    global _AGENT_OVERRIDE
    _AGENT_OVERRIDE = agent


def last_smart_extract_summary() -> dict[str, Any] | None:
    return dict(_LAST_SUMMARY) if _LAST_SUMMARY else None


def _resolve_llm_config(profile_id: str | None) -> dict[str, Any]:
    settings = get_settings_runtime()
    store = settings.route_store
    profile = None
    if profile_id:
        profile = store.get_profile(str(profile_id))
    if profile is None:
        public_rows = [p.to_public_dict() for p in store.profiles.values()]
        picked = pick_flash_profile(public_rows)
        if picked:
            profile = store.get_profile(str(picked.get("profile_id")))
    if profile is None:
        profile = store.resolve_profile("Teacher", None)

    api_key = ""
    if profile.api_key_ref:
        secret = store.keys.get(profile.api_key_ref)
        api_key = secret or ""
    return {
        "profile_id": profile.profile_id,
        "display_name": profile.display_name,
        "provider": profile.provider,
        "model_id": profile.model_id,
        "endpoint": profile.endpoint,
        "api_key": api_key,
    }


def _build_agent() -> BrowserUseExtractionAgent:
    if _AGENT_OVERRIDE is not None:
        return _AGENT_OVERRIDE
    # CI / pytest stay on mock unless explicitly overridden.
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("CI"):
        return BrowserUseExtractionAgent(runner=MockBrowserRunner())
    force = os.environ.get("AILOS_SMART_EXTRACT", "").strip().lower()
    if force in {"mock", "stub"}:
        return BrowserUseExtractionAgent(runner=MockBrowserRunner())
    return BrowserUseExtractionAgent(runner=LiveBrowserUseRunner())


def run_smart_extract(
    *,
    site_source_id: UUID,
    profile_id: str | None = None,
) -> dict[str, Any]:
    """Run intelligent extraction for one site source and ingest proposals."""
    global _LAST_SUMMARY
    engine = get_content_engine()
    try:
        src = engine.registry.require(site_source_id)
    except SiteSourceError as exc:
        summary = {
            "status": "error",
            "detail": str(exc),
            "extracted_count": 0,
            "ingested_count": 0,
            "qa_pass_count": 0,
            "pages_visited": 0,
            "max_pages": 0,
            "token_usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
            "item_ids": [],
            "abandon_reason": None,
            "errors": [{"detail": str(exc)}],
        }
        _LAST_SUMMARY = summary
        note_console_error("smart_extract_error", str(exc))
        return summary

    if not src.smart_extract:
        summary = {
            "status": "error",
            "detail": "smart_extract_disabled",
            "site_source_id": str(src.id),
            "extracted_count": 0,
            "ingested_count": 0,
            "qa_pass_count": 0,
            "pages_visited": 0,
            "max_pages": int(engine.policy.max_urls_per_run),
            "token_usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
            "item_ids": [],
            "abandon_reason": None,
            "errors": [
                {
                    "detail": "smart_extract_disabled",
                    "message": "站点未开启「使用智能采集」",
                }
            ],
        }
        _LAST_SUMMARY = summary
        note_console_error("smart_extract_disabled", "站点未开启智能采集")
        return summary

    max_pages = max(0, int(engine.policy.max_urls_per_run))
    llm_config = _resolve_llm_config(profile_id)
    agent = _build_agent()
    result = agent.extract(
        base_url=src.base_url,
        max_pages=max_pages,
        llm_config=llm_config,
        check_robots=True,
    )

    item_ids: list[str] = []
    errors: list[dict[str, str]] = []
    if result.status == "ok":
        for q in result.questions:
            try:
                item = engine.ingest_paste(
                    text=q.to_paste_text(),
                    source_url=q.source_url or src.base_url,
                    source_layer=SourceLayer.INTERNET,
                )
                # Bind site_source for progress/audit (paste path may omit it).
                item.site_source_id = src.id
                item_ids.append(str(item.id))
            except Exception as exc:  # noqa: BLE001
                errors.append({"detail": "ingest_failed", "message": str(exc)})

    summary = {
        "status": result.status if not (result.status == "ok" and errors and not item_ids) else "error",
        "detail": result.detail,
        "site_source_id": str(src.id),
        "site_name": src.name,
        "profile_id": llm_config.get("profile_id"),
        "extracted_count": len(result.questions),
        "ingested_count": len(item_ids),
        # Newly ingested items are never QA-passed / selectable.
        "qa_pass_count": 0,
        "pages_visited": result.pages_visited,
        "max_pages": result.max_pages,
        "token_usage": dict(result.token_usage),
        "abandon_reason": result.abandon_reason,
        "item_ids": item_ids,
        "errors": errors
        + (
            [{"detail": result.detail or result.status}]
            if result.status != "ok" and result.detail
            else []
        ),
        "questions_preview": [q.to_dict() for q in result.questions[:3]],
    }
    _LAST_SUMMARY = summary
    if summary["status"] != "ok":
        note_console_error(
            summary.get("abandon_reason") or summary.get("detail") or "smart_extract_error",
            str(summary.get("detail") or summary["status"]),
        )
    return summary


def format_question_like_paste(q: ExtractedQuestion) -> str:
    """Public helper for contract tests — same serialization as ingest."""
    return q.to_paste_text()
