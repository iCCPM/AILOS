"""TP-30: manual crawl trigger (skip idle) + TP-27 outside-idle regression."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, time
from unittest.mock import MagicMock

import pytest
from ailos_domain.content import ContentEngine, CrawlPolicy, IdleWindow
from ailos_domain.content.ports import FetchResult
from ailos_domain.knowledge import load_sz_junior_math_graph
from fastapi.testclient import TestClient

from ailos_api.crawl_loop import (
    reset_crawl_loop_state,
    run_crawl_tick,
    run_manual_crawl_once_sync,
    set_crawl_loop_enabled,
)
from ailos_api.http_app import create_app


@pytest.fixture(autouse=True)
def _stub_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILOS_CONTENT_FETCHER", "stub")
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "stub")
    monkeypatch.setenv("AILOS_CRAWL_LOOP", "0")
    monkeypatch.setenv("AILOS_EVENT_STORE", "memory")


def _engine_with_mock_fetcher(*, outside_idle: bool = True) -> tuple[ContentEngine, MagicMock]:
    fetcher = MagicMock()
    fetcher.list_candidate_urls.return_value = ("https://example.com/q1",)
    fetcher.fetch.return_value = FetchResult(
        url="https://example.com/q1",
        body_text="1+1=?",
    )
    idle = (
        IdleWindow(start=time(2, 0), end=time(6, 0), label="night")
        if outside_idle
        else IdleWindow(start=time(0, 0), end=time(23, 59), label="all_day")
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
        idle_windows=(idle,),
        live_throttle=False,
    )
    engine.add_site_source(name="ex", base_url="https://example.com/")
    return engine, fetcher


def test_manual_trigger_runs_outside_idle_and_marks_manual(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC: 手动触发立即执行且 log 标记 manual。"""
    reset_crawl_loop_state()
    engine, fetcher = _engine_with_mock_fetcher(outside_idle=True)
    monkeypatch.setattr("ailos_api.content_runtime.get_content_engine", lambda: engine)

    # Noon — outside default night idle window.
    now = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)
    summary = run_manual_crawl_once_sync(now=now)
    assert summary["trigger_source"] == "manual"
    assert summary["status"] == "ok"
    assert summary["fetch_count"] >= 1
    assert summary["ingest_count"] >= 1
    fetcher.fetch.assert_called()
    assert engine.scheduler is not None
    assert any(e.trigger_source == "manual" for e in engine.scheduler.fetch_log)
    assert all(
        e.trigger_source == "manual"
        for e in engine.scheduler.fetch_log
        if e.status == "ok"
    )
    reset_crawl_loop_state()


def test_crawl_loop_outside_idle_does_not_fetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TP-27 AC regression: auto tick outside idle → zero fetch."""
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


def test_trigger_crawl_once_command_http(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_crawl_loop_state()
    engine, _fetcher = _engine_with_mock_fetcher(outside_idle=True)
    monkeypatch.setattr("ailos_api.content_runtime.get_content_engine", lambda: engine)

    client = TestClient(create_app())
    res = client.post("/commands", json={"command_type": "TriggerCrawlOnce"})
    assert res.status_code == 200
    body = res.json()
    assert body["command_type"] == "TriggerCrawlOnce"
    assert body["payload"]["trigger_source"] == "manual"
    assert body["payload"]["fetch_count"] >= 1
    assert any(e.trigger_source == "manual" for e in engine.scheduler.fetch_log)
    reset_crawl_loop_state()


@pytest.mark.skipif(
    not os.environ.get("AILOS_DATABASE_URL", "").strip(),
    reason="needs AILOS_DATABASE_URL",
)
def test_manual_trigger_source_persists_postgres(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import psycopg

    from ailos_api.crawl_persist import upsert_fetch_logs, upsert_site_source
    from ailos_api.db import apply_migrations

    dsn = os.environ["AILOS_DATABASE_URL"].strip()
    apply_migrations(dsn)
    reset_crawl_loop_state()
    engine, _ = _engine_with_mock_fetcher(outside_idle=True)
    engine.on_site_source_changed = upsert_site_source
    engine.on_fetch_logs_changed = upsert_fetch_logs
    # Persist site_source first so FK on crawl_fetch_log succeeds.
    for src in engine.list_site_sources():
        upsert_site_source(src)
    monkeypatch.setattr("ailos_api.content_runtime.get_content_engine", lambda: engine)

    summary = run_manual_crawl_once_sync(
        now=datetime(2026, 8, 17, 12, 0, tzinfo=UTC)
    )
    assert summary["status"] == "ok", summary
    assert engine.scheduler is not None
    entry = next(e for e in engine.scheduler.fetch_log if e.status == "ok")
    with psycopg.connect(dsn) as conn:
        row = conn.execute(
            "SELECT trigger_source FROM crawl_fetch_log WHERE id = %s",
            (entry.id,),
        ).fetchone()
    assert row is not None
    assert row[0] == "manual"
    reset_crawl_loop_state()
