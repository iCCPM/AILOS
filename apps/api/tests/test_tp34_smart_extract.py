"""TP-34: browser-use smart extract — CI mock, contract + redline (zero Playwright)."""

from __future__ import annotations

import sys
from uuid import UUID

import pytest
from ailos_domain.content import SourceLayer
from ailos_domain.content.selector import ItemSelector
from fastapi.testclient import TestClient

from ailos_api.browser_use_agent import (
    BrowserUseExtractionAgent,
    ExtractedQuestion,
    MockBrowserRunner,
    parse_agent_json_payload,
)
from ailos_api.content_runtime import get_content_engine, reset_content_engine
from ailos_api.http_app import create_app
from ailos_api.smart_extract_runtime import (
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


# Redline covered above: ingested ≠ published / selectable.
