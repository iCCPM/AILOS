"""TP-34: browser-use smart extract — CI mock, contract + redline (zero Playwright)."""

from __future__ import annotations

import json
import sys
import types
from typing import Any
from uuid import UUID

import httpx
import pytest
from ailos_domain.ai.openai_compatible import chat_completions_url
from ailos_domain.content import SourceLayer
from ailos_domain.content.selector import ItemSelector
from fastapi.testclient import TestClient

from ailos_api.browser_use_agent import (
    BrowserUseExtractionAgent,
    ExtractedQuestion,
    LiveBrowserUseRunner,
    MockBrowserRunner,
    chat_openai_ainvoke_body,
    chat_openai_kwargs,
    parse_agent_json_payload,
)
from ailos_api.content_runtime import get_content_engine, reset_content_engine
from ailos_api.http_app import create_app
from ailos_api.settings_runtime import get_settings_runtime, reset_settings_runtime
from ailos_api.smart_extract_runtime import (
    _resolve_llm_config,
    format_question_like_paste,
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
    set_smart_extract_agent_override(None)
    yield
    set_smart_extract_agent_override(None)
    reset_content_engine()


def test_ci_isolation_never_imports_playwright(monkeypatch: pytest.MonkeyPatch) -> None:
    """AC: adapter path runs without Playwright / browser_use imports."""
    for name in list(sys.modules):
        if name == "playwright" or name.startswith("playwright.") or name.startswith(
            "browser_use"
        ):
            del sys.modules[name]

    monkeypatch.setattr(
        "ailos_api.browser_use_agent.robots_allows", lambda *a, **k: True
    )
    q = ExtractedQuestion(
        stem="Δ = b² − 4ac 的名称是？",
        answer="判别式",
        knowledge_point_candidates=("ALG-QUAD-L4-formula",),
        source_url="https://fixtures.ailos.local/q",
    )
    set_smart_extract_agent_override(
        BrowserUseExtractionAgent(runner=MockBrowserRunner(questions=[q]))
    )
    engine = get_content_engine()
    src = engine.add_site_source(
        name="fixture",
        base_url="https://fixtures.ailos.local",
        smart_extract=True,
    )
    summary = run_smart_extract(site_source_id=src.id)
    assert summary["status"] == "ok"
    assert summary["ingested_count"] >= 1
    assert not any(
        m == "playwright" or m.startswith("playwright.") for m in sys.modules
    )
    assert not any(m.startswith("browser_use") for m in sys.modules)


def test_paste_contract_isomorphic_with_ingest_paste() -> None:
    """AC: agent paste serialization matches IngestContentPaste ingest shape."""
    engine = get_content_engine()
    q = ExtractedQuestion(
        stem="求根公式题干",
        options=("x=1", "x=3"),
        answer="x=3 或 x=-1",
        explanation="代入求根公式",
        knowledge_point_candidates=("ALG-QUAD-L4-formula",),
        source_url="https://example.com/a",
    )
    text = format_question_like_paste(q)
    paste_item = engine.ingest_paste(
        text=text,
        source_url=q.source_url,
        source_layer=SourceLayer.INTERNET,
    )
    agent_item = engine.ingest_paste(
        text=q.to_paste_text(),
        source_url=q.source_url,
        source_layer=SourceLayer.INTERNET,
    )
    assert set(paste_item.to_dict().keys()) == set(agent_item.to_dict().keys())
    assert paste_item.source_layer == agent_item.source_layer == SourceLayer.INTERNET
    assert paste_item.pipeline_status.value == "ingested"
    assert agent_item.pipeline_status.value == "ingested"
    assert paste_item.quality_reviewed is False
    assert agent_item.is_selectable is False


def test_redline_unreviewed_smart_extract_not_selectable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC: smart-extract proposals cannot be selected before Review/publish."""
    monkeypatch.setattr(
        "ailos_api.browser_use_agent.robots_allows", lambda *a, **k: True
    )
    q = ExtractedQuestion(
        stem="未审核不得选题",
        answer="x=1",
        knowledge_point_candidates=("ALG-QUAD-L4-formula",),
        source_url="https://fixtures.ailos.local/u",
    )
    set_smart_extract_agent_override(
        BrowserUseExtractionAgent(runner=MockBrowserRunner(questions=[q]))
    )
    engine = get_content_engine()
    src = engine.add_site_source(
        name="smart",
        base_url="https://fixtures.ailos.local",
        smart_extract=True,
    )
    summary = run_smart_extract(site_source_id=src.id)
    assert summary["ingested_count"] == 1
    assert summary["qa_pass_count"] == 0
    item_id = UUID(summary["item_ids"][0])
    item = engine.store.get(item_id)
    assert item is not None
    assert item.pipeline_status.value == "ingested"
    assert item.is_selectable is False
    selector = ItemSelector(store=engine.store)
    selected = selector.select(knowledge_point_ids=["ALG-QUAD-L4-formula"])
    if selected is not None:
        assert selected.content_item_id != item_id
    published_ids = {q.content_item_id for q in engine.store.questions_published()}
    assert item_id not in published_ids


def test_run_smart_extract_command_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ailos_api.browser_use_agent.robots_allows", lambda *a, **k: True
    )
    set_smart_extract_agent_override(
        BrowserUseExtractionAgent(
            runner=MockBrowserRunner(
                questions=[
                    ExtractedQuestion(
                        stem="命令路径题",
                        answer="ok",
                        source_url="https://fixtures.ailos.local/c",
                    )
                ]
            )
        )
    )
    client = TestClient(create_app())
    add = client.post(
        "/commands",
        json={
            "command_type": "AddSiteSource",
            "name": "demo",
            "base_url": "https://fixtures.ailos.local",
            "smart_extract": True,
        },
    )
    assert add.status_code == 200
    sid = add.json()["payload"]["id"]
    assert add.json()["payload"]["smart_extract"] is True

    tog = client.post(
        "/commands",
        json={
            "command_type": "UpdateSiteSourceSmartExtract",
            "site_source_id": sid,
            "smart_extract": True,
        },
    )
    assert tog.status_code == 200

    run = client.post(
        "/commands",
        json={"command_type": "RunSmartExtract", "site_source_id": sid},
    )
    assert run.status_code == 200
    body = run.json()
    assert body["status"] == "ok"
    assert body["payload"]["ingested_count"] >= 1
    assert body["payload"]["qa_pass_count"] == 0
    assert "token_usage" in body["payload"]


def test_abandon_captcha_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ailos_api.browser_use_agent.robots_allows", lambda *a, **k: True
    )
    set_smart_extract_agent_override(
        BrowserUseExtractionAgent(
            runner=MockBrowserRunner(abandon_reason="captcha")
        )
    )
    engine = get_content_engine()
    src = engine.add_site_source(
        name="walled",
        base_url="https://fixtures.ailos.local",
        smart_extract=True,
    )
    summary = run_smart_extract(site_source_id=src.id)
    assert summary["status"] == "abandoned"
    assert summary["abandon_reason"] == "captcha"
    assert summary["ingested_count"] == 0


def test_parse_agent_json_payload() -> None:
    raw = """
    ```json
    {"questions":[{"stem":"s","options":["a"],"answer":"a",
      "explanation":"e","knowledge_point_candidates":["k"],"source_url":"https://x"}],
     "pages_visited":2,"abandon_reason":null}
    ```
    """
    qs, abandon, pages = parse_agent_json_payload(raw)
    assert len(qs) == 1
    assert qs[0].stem == "s"
    assert abandon is None
    assert pages == 2


def test_parse_agent_json_payload_without_structured_output_fence() -> None:
    """Closing json_schema still leaves text JSON; parser does not need response_format."""
    raw = (
        "Done. Extracted questions follow.\n"
        '{"questions":[{"stem":"无结构化输出","options":[],"answer":"1",'
        '"explanation":null,"knowledge_point_candidates":[],'
        '"source_url":"https://x"}],"pages_visited":1,"abandon_reason":null}'
    )
    qs, abandon, pages = parse_agent_json_payload(raw)
    assert len(qs) == 1
    assert qs[0].stem == "无结构化输出"
    assert abandon is None
    assert pages == 1


def test_chat_openai_kwargs_disable_json_schema_response_format() -> None:
    """Official browser-use 0.13.8 flags for upstreams that reject json_schema."""
    kwargs = chat_openai_kwargs(
        {
            "model_id": "deepseek-v4-flash",
            "endpoint": "https://llm.mock.test/v1/chat/completions",
            "api_key": "sk-test",
        }
    )
    assert kwargs["model"] == "deepseek-v4-flash"
    assert kwargs["base_url"] == "https://llm.mock.test/v1"
    assert kwargs["dont_force_structured_output"] is True
    assert kwargs["add_schema_to_system_prompt"] is True


def test_mock_llm_request_body_omits_response_format() -> None:
    """Regression (owner 真机): ChatOpenAI default json_schema → OpenCode Go 400.

    Mock the LLM HTTP layer (httpx.MockTransport) — CI zero network / zero browser.
    Agent steps pass a Pydantic output_format; with official flags the body must
    not carry response_format (or at least not type=json_schema).
    """
    kwargs = chat_openai_kwargs(
        {
            "model_id": "deepseek-v4-flash",
            "endpoint": "https://llm.mock.test/v1",
            "api_key": "sk-test",
        }
    )
    messages = [
        {"role": "system", "content": "extract math questions as JSON"},
        {"role": "user", "content": "from https://fixtures.ailos.local"},
    ]
    # Truthy output_format: browser-use Agent always passes AgentOutput schema.
    body = chat_openai_ainvoke_body(
        model=kwargs["model"],
        messages=messages,
        output_format=object(),
        dont_force_structured_output=kwargs["dont_force_structured_output"],
    )
    assert "response_format" not in body
    forced = chat_openai_ainvoke_body(
        model=kwargs["model"],
        messages=messages,
        output_format=object(),
        dont_force_structured_output=False,
    )
    assert forced["response_format"]["type"] == "json_schema"

    captured: list[dict[str, Any]] = []
    payload = {
        "questions": [
            {
                "stem": "求根公式",
                "options": [],
                "answer": "x=1",
                "explanation": "e",
                "knowledge_point_candidates": [],
                "source_url": "https://fixtures.ailos.local/q",
            }
        ],
        "pages_visited": 1,
        "abandon_reason": None,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "llm.mock.test"
        captured.append(json.loads(request.content.decode()))
        content = "Here you go:\n```json\n" + json.dumps(payload) + "\n```"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": content}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    url = chat_completions_url(str(kwargs["base_url"]))
    resp = client.post(url, json=body)
    assert resp.status_code == 200
    assert captured, "LLM HTTP layer was not invoked"
    sent = captured[0]
    rf = sent.get("response_format")
    assert rf is None or (
        isinstance(rf, dict) and rf.get("type") != "json_schema"
    )
    content = resp.json()["choices"][0]["message"]["content"]
    qs, abandon, pages = parse_agent_json_payload(content)
    assert len(qs) == 1
    assert qs[0].stem == "求根公式"
    assert abandon is None
    assert pages == 1


def test_live_runner_wires_chat_openai_compat_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LiveBrowserUseRunner must pass official flags into ChatOpenAI (no Playwright)."""
    seen: dict[str, Any] = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            seen.update(kwargs)
            raise RuntimeError("stop-before-agent-run")

    class FakeAgent:
        def __init__(self, **kwargs: Any) -> None:
            raise AssertionError("Agent must not start in this test")

    fake_mod = types.ModuleType("browser_use")
    fake_mod.Agent = FakeAgent  # type: ignore[attr-defined]
    fake_mod.ChatOpenAI = FakeChatOpenAI  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "browser_use", fake_mod)

    result = LiveBrowserUseRunner().run(
        task="extract",
        base_url="https://fixtures.ailos.local",
        max_pages=1,
        llm_config={
            "model_id": "deepseek-v4-flash",
            "endpoint": "https://llm.mock.test/v1/chat/completions",
            "api_key": "sk-test",
        },
    )
    assert seen["dont_force_structured_output"] is True
    assert seen["add_schema_to_system_prompt"] is True
    assert seen["model"] == "deepseek-v4-flash"
    assert seen["base_url"] == "https://llm.mock.test/v1"
    assert result.status == "error"
    assert "stop-before-agent-run" in (result.detail or "")


def test_resolve_llm_config_picks_app_settings_flash_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression (owner 真机): non-stub flash in AppSettingsQuery must be selected.

    Archives listed by GET /queries/app-settings are the source of truth, even
    when they are not keyed in route_store.profiles (the previous miss path).
    """
    reset_settings_runtime()
    settings = get_settings_runtime()
    from ailos_domain.ai.model_routes import ModelRouteEntry
    from ailos_domain.ai.registry import AICapability

    # Flash fallback must not be shadowed by a Collecting binding (TP-38).
    for key, entry in list(settings.route_store.routes.items()):
        if entry.capability == AICapability.COLLECTING.value:
            settings.route_store.routes[key] = ModelRouteEntry(
                role=entry.role,
                capability=entry.capability,
                profile_ref=None,
            )
    flash_row = {
        "profile_id": "profile-deepseek4flash",
        "display_name": "deepseek4flash",
        "provider": "deepseek",
        "model_id": "deepseek-chat",
        "endpoint": "https://api.deepseek.com/v1",
        "api_key_ref": None,
    }
    real_query = settings.app_settings_query

    def _query(student_id=None):
        body = real_query(student_id)
        # Query payload is the only source of truth — not route_store.profiles.
        body["model_profiles"] = [flash_row]
        return body

    monkeypatch.setattr(settings, "app_settings_query", _query)

    cfg = _resolve_llm_config(None)
    assert cfg["profile_id"] == flash_row["profile_id"]
    assert cfg["provider"] != "stub"
    assert cfg["display_name"] == "deepseek4flash"

    monkeypatch.setattr(
        "ailos_api.browser_use_agent.robots_allows", lambda *a, **k: True
    )
    set_smart_extract_agent_override(
        BrowserUseExtractionAgent(
            runner=MockBrowserRunner(
                questions=[
                    ExtractedQuestion(
                        stem="档案优选回归",
                        answer="ok",
                        source_url="https://fixtures.ailos.local/p",
                    )
                ]
            )
        )
    )
    engine = get_content_engine()
    src = engine.add_site_source(
        name="flash-pick",
        base_url="https://fixtures.ailos.local",
        smart_extract=True,
    )
    try:
        summary = run_smart_extract(site_source_id=src.id)
        assert summary["profile_id"] == flash_row["profile_id"]
        assert summary["provider"] != "stub"
        assert summary["display_name"] == "deepseek4flash"
    finally:
        reset_settings_runtime()


# Redline covered above: ingested ≠ published / selectable.
