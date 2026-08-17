"""TP-27 API: crawl loop idle gate, search contract, fetch_log persistence."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, time
from unittest.mock import MagicMock
from uuid import uuid4

import psycopg
import pytest
from ailos_domain.content import (
    ContentEngine,
    CrawlPolicy,
    IdleWindow,
    StubFetcher,
    StubSiteSearchProvider,
)
from ailos_domain.content.discovery import DiscoveredSiteCandidate
from ailos_domain.content.ports import FetchResult
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.testing.pg_guard import guarded_drop_schema_public
from fastapi.testclient import TestClient

from ailos_api.crawl_loop import (
    reset_crawl_loop_state,
    run_crawl_tick,
    set_crawl_loop_enabled,
)
from ailos_api.crawl_persist import upsert_fetch_logs, upsert_site_source
from ailos_api.db import apply_migrations
from ailos_api.html_search_provider import parse_ddg_html
from ailos_api.http_app import create_app

_DSN = os.environ.get("AILOS_DATABASE_URL", "").strip() or None


@pytest.fixture(autouse=True)
def _stub_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILOS_CONTENT_FETCHER", "stub")
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "stub")
    monkeypatch.setenv("AILOS_CRAWL_LOOP", "0")
    monkeypatch.setenv("AILOS_EVENT_STORE", "memory")


def test_crawl_loop_outside_idle_does_not_fetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_crawl_loop_state()
    set_crawl_loop_enabled(True)

    fetcher = MagicMock()
    fetcher.list_candidate_urls.return_value = ("https://example.com/a",)
    fetcher.fetch.side_effect = AssertionError("must not fetch outside idle")

    engine = ContentEngine(
        graph=load_sz_junior_math_graph(),
        fetcher=fetcher,
        policy=CrawlPolicy(
            max_concurrent=1,
            request_interval_seconds=0,
            max_urls_per_run=5,
            enabled=True,
        ),
        idle_windows=(IdleWindow(start=time(2, 0), end=time(6, 0), label="night"),),
        live_throttle=False,
    )
    engine.add_site_source(name="ex", base_url="https://example.com/")
    monkeypatch.setattr("ailos_api.content_runtime.get_content_engine", lambda: engine)

    state = asyncio.run(run_crawl_tick(now=datetime(2026, 8, 16, 12, 0, tzinfo=UTC)))
    assert state.last_status == "skipped_idle"
    fetcher.fetch.assert_not_called()
    fetcher.list_candidate_urls.assert_not_called()
    reset_crawl_loop_state()


def test_ddg_html_parser_output_matches_stub_shape() -> None:
    html = """
    <html><body>
      <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fmath">
        Math Site
      </a>
      <a class="result__snippet">Junior math exercises</a>
    </body></html>
    """
    parsed = parse_ddg_html(html)
    assert parsed
    title, url, snippet = parsed[0]
    hit = DiscoveredSiteCandidate(
        id=uuid4(),
        name=title,
        base_url="https://example.com/",
        snippet=snippet,
        discovered_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    stub = StubSiteSearchProvider().search("x", limit=1)[0]
    assert set(hit.to_dict().keys()) == set(stub.to_dict().keys())
    assert url.startswith("https://example.com")


def test_scheduler_status_query_and_toggle() -> None:
    reset_crawl_loop_state()
    client = TestClient(create_app())
    res = client.get("/queries/crawl-scheduler")
    assert res.status_code == 200
    body = res.json()
    assert "scheduler" in body
    assert set(body["scheduler"].keys()) >= {
        "enabled",
        "last_status",
        "last_fetch_count",
        "last_ingest_count",
        "last_error",
        "tick_seconds",
    }
    tog = client.post(
        "/commands",
        json={"command_type": "SetCrawlSchedulerEnabled", "enabled": True},
    )
    assert tog.status_code == 200
    assert tog.json()["payload"]["enabled"] is True
    reset_crawl_loop_state()


@pytest.mark.skipif(_DSN is None, reason="AILOS_DATABASE_URL required")
def test_fetch_log_backfill_persists_to_postgres() -> None:
    assert _DSN is not None
    with psycopg.connect(_DSN, autocommit=True) as conn:
        guarded_drop_schema_public(conn)
        conn.execute("CREATE SCHEMA public")
    apply_migrations(_DSN)

    base = "https://fixtures.ailos.local/persist"
    page_url = f"{base}/q1"
    fetcher = StubFetcher(
        pages={
            page_url: FetchResult(
                url=page_url,
                body_text="求根公式 Δ = b² − 4ac。",
                content_type="text/plain",
                status_code=200,
            ),
        },
        listings={base: (page_url,)},
    )
    engine = ContentEngine(
        graph=load_sz_junior_math_graph(),
        fetcher=fetcher,
        policy=CrawlPolicy(
            max_concurrent=1,
            request_interval_seconds=0,
            max_urls_per_run=5,
            enabled=True,
        ),
        idle_windows=(IdleWindow(start=time(0, 0), end=time(23, 59), label="all"),),
        live_throttle=False,
        on_site_source_changed=upsert_site_source,
        on_fetch_logs_changed=upsert_fetch_logs,
    )
    engine.add_site_source(name="persist", base_url=base)
    items = engine.crawl_and_ingest(now=datetime(2026, 8, 16, 3, 0, tzinfo=UTC))
    assert len(items) == 1
    item_id = items[0].id
    assert engine.scheduler is not None
    log = next(e for e in engine.scheduler.fetch_log if e.status == "ok")
    assert log.content_item_id == item_id

    with psycopg.connect(_DSN) as conn:
        row = conn.execute(
            "SELECT content_item_id FROM crawl_fetch_log WHERE id = %s",
            (log.id,),
        ).fetchone()
    assert row is not None
    assert row[0] == item_id
