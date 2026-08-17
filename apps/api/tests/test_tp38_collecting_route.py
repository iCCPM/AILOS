"""TP-38: Collecting capability route binds smart-extract LLM (else flash pick)."""

from __future__ import annotations

import pytest
from ailos_domain.ai.model_routes import ModelRouteEntry
from ailos_domain.ai.registry import AICapability, AIRole

from ailos_api.browser_use_agent import (
    BrowserUseExtractionAgent,
    ExtractedQuestion,
    MockBrowserRunner,
)
from ailos_api.content_runtime import get_content_engine, reset_content_engine
from ailos_api.settings_runtime import get_settings_runtime, reset_settings_runtime
from ailos_api.smart_extract_runtime import (
    _resolve_llm_config,
    run_smart_extract,
    set_smart_extract_agent_override,
)


@pytest.fixture(autouse=True)
def _stub_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILOS_CONTENT_FETCHER", "stub")
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "stub")
    monkeypatch.setenv("AILOS_CRAWL_LOOP", "0")
    monkeypatch.setenv("AILOS_EVENT_STORE", "memory")
    monkeypatch.setenv("AILOS_SMART_EXTRACT", "mock")
    reset_content_engine()
    reset_settings_runtime()
    set_smart_extract_agent_override(None)
    yield
    set_smart_extract_agent_override(None)
    reset_settings_runtime()
    reset_content_engine()


def _unbind_collecting(store) -> None:
    for key, entry in list(store.routes.items()):
        if entry.capability == AICapability.COLLECTING.value:
            store.routes[key] = ModelRouteEntry(
                role=entry.role,
                capability=entry.capability,
                profile_ref=None,
            )


def _run_extract(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "ailos_api.browser_use_agent.robots_allows", lambda *a, **k: True
    )
    set_smart_extract_agent_override(
        BrowserUseExtractionAgent(
            runner=MockBrowserRunner(
                questions=[
                    ExtractedQuestion(
                        stem="采集路由回归",
                        answer="ok",
                        source_url="https://fixtures.ailos.local/c",
                    )
                ]
            )
        )
    )
    engine = get_content_engine()
    src = engine.add_site_source(
        name="collecting-route",
        base_url="https://fixtures.ailos.local",
        smart_extract=True,
    )
    return run_smart_extract(site_source_id=src.id)


def test_collecting_route_binding_wins_over_flash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC: configured Collecting route → RunSmartExtract uses that profile_id."""
    settings = get_settings_runtime()
    store = settings.route_store
    bound = store.upsert_profile(
        display_name="kimi-collect",
        provider="kimi",
        model_id="kimi-k2",
        endpoint="https://api.moonshot.cn/v1",
        api_key="sk-test-collect",
    )
    store.upsert_profile(
        display_name="deepseek4flash",
        provider="deepseek",
        model_id="deepseek-chat",
        endpoint="https://api.deepseek.com/v1",
        api_key="sk-test-flash",
    )
    store.upsert_route(
        role=AIRole.TEACHER.value,
        capability=AICapability.COLLECTING.value,
        profile_ref=bound.profile_id,
    )

    cfg = _resolve_llm_config(None)
    assert cfg["profile_id"] == bound.profile_id
    assert cfg["display_name"] == "kimi-collect"
    assert cfg["profile_source"] == "collecting_route"

    summary = _run_extract(monkeypatch)
    assert summary["profile_id"] == bound.profile_id
    assert summary["display_name"] == "kimi-collect"
    assert summary["profile_source"] == "collecting_route"


def test_unconfigured_collecting_falls_back_to_flash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC: no Collecting binding → flash pick from AppSettingsQuery profiles."""
    settings = get_settings_runtime()
    store = settings.route_store
    _unbind_collecting(store)
    flash = store.upsert_profile(
        display_name="deepseek4flash",
        provider="deepseek",
        model_id="deepseek-chat",
        endpoint="https://api.deepseek.com/v1",
        api_key="sk-test-flash",
    )
    flash_row = flash.to_public_dict()
    real_query = settings.app_settings_query

    def _query(student_id=None):
        body = real_query(student_id)
        body["model_profiles"] = [flash_row]
        return body

    monkeypatch.setattr(settings, "app_settings_query", _query)

    cfg = _resolve_llm_config(None)
    assert cfg["profile_id"] == flash.profile_id
    assert cfg["provider"] != "stub"
    assert cfg["profile_source"] == "flash_pick"

    summary = _run_extract(monkeypatch)
    assert summary["profile_id"] == flash.profile_id
    assert summary["display_name"] == "deepseek4flash"
    assert summary["profile_source"] == "flash_pick"
