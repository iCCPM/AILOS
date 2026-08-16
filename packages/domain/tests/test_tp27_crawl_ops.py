"""TP-27 domain: fetch_log backfill + stub search shape (no API imports)."""

from __future__ import annotations

from datetime import UTC, datetime, time

from ailos_domain.content import (
    ContentEngine,
    CrawlPolicy,
    IdleWindow,
    StubFetcher,
    StubSiteSearchProvider,
)
from ailos_domain.content.ports import FetchResult
from ailos_domain.knowledge import load_sz_junior_math_graph


def _engine_with_fetcher(fetcher: StubFetcher) -> ContentEngine:
    return ContentEngine(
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
        search_provider=StubSiteSearchProvider(),
    )


def test_crawl_and_ingest_backfills_content_item_id() -> None:
    base = "https://fixtures.ailos.local/backfill"
    page_url = f"{base}/q1"
    fetcher = StubFetcher(
        pages={
            page_url: FetchResult(
                url=page_url,
                body_text="解方程 x^2=1，写出两根。",
                content_type="text/plain",
                status_code=200,
            ),
        },
        listings={base: (page_url,)},
    )
    engine = _engine_with_fetcher(fetcher)
    engine.add_site_source(name="bf", base_url=base)
    now = datetime(2026, 8, 16, 3, 0, tzinfo=UTC)
    items = engine.crawl_and_ingest(now=now)
    assert len(items) == 1
    assert engine.scheduler is not None
    ok_logs = [e for e in engine.scheduler.fetch_log if e.status == "ok"]
    assert len(ok_logs) == 1
    assert ok_logs[0].content_item_id == items[0].id
    assert engine.store.get(ok_logs[0].content_item_id) is not None


def test_stub_search_provider_candidate_shape() -> None:
    stub = StubSiteSearchProvider()
    hits = stub.search("初中数学", limit=2)
    assert hits
    keys = set(hits[0].to_dict().keys())
    assert keys == {"id", "name", "base_url", "snippet", "discovered_at"}
