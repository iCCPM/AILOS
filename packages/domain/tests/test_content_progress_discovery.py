"""TP-26 discovery + progress aggregation (offline)."""

from __future__ import annotations

from datetime import UTC, datetime, time

from ailos_domain.content import (
    ContentEngine,
    CrawlPolicy,
    IdleWindow,
    PipelineStatus,
    SourceLayer,
    StubSiteSearchProvider,
    TaggingInput,
    build_content_progress,
    load_recorded_fetcher,
)
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.subjects import Subject


def test_discover_does_not_register_until_confirm() -> None:
    engine = ContentEngine(
        graph=load_sz_junior_math_graph(),
        search_provider=StubSiteSearchProvider(),
    )
    hits = engine.discover_site_sources("二次函数", limit=2)
    assert len(hits) >= 1
    assert engine.list_site_sources() == ()
    assert len(engine.list_discovery_candidates()) >= 1

    src = engine.confirm_discovered_site_source(hits[0].id)
    assert src.base_url.startswith("https://fixtures.ailos.local/discover/")
    assert any(s.id == src.id for s in engine.list_site_sources())
    assert all(c.id != hits[0].id for c in engine.list_discovery_candidates())


def test_progress_aggregates_match_store() -> None:
    engine = ContentEngine(
        graph=load_sz_junior_math_graph(),
        fetcher=load_recorded_fetcher(),
        policy=CrawlPolicy(
            max_concurrent=1,
            request_interval_seconds=0,
            max_urls_per_run=10,
            enabled=True,
        ),
        idle_windows=(IdleWindow(start=time(0, 0), end=time(23, 59), label="all"),),
    )
    engine.add_site_source(name="f", base_url="https://fixtures.ailos.local/math")
    engine.ingest_paste(
        text="未解析条目",
        source_layer=SourceLayer.OFFICIAL,
        subject=Subject.MATHEMATICS.value,
    )
    tagging = TaggingInput(
        l2_id="ALG-QUAD",
        l4_id="ALG-QUAD-L4-vieta",
        competency="apply",
        skill_ids=("bloom-apply",),
    )
    engine.crawl_and_ingest(
        now=datetime(2026, 8, 16, 3, 0, tzinfo=UTC),
        default_tagging=tagging,
    )

    progress = build_content_progress(
        registry=engine.registry,
        store=engine.store,
        fetch_log=engine.scheduler.fetch_log if engine.scheduler else [],
        recent_n=10,
    )
    assert progress["site_source_count"] == 1
    assert progress["item_count"] == len(engine.store.all_items())
    assert sum(progress["by_pipeline_status"].values()) == progress["item_count"]
    assert sum(progress["by_subject"].values()) == progress["item_count"]
    assert sum(progress["by_item_kind"].values()) == progress["item_count"]
    assert "unknown" in progress["by_item_kind"] or "multiple_choice" in progress[
        "by_item_kind"
    ]
    assert any(
        i.pipeline_status == PipelineStatus.PUBLISHED for i in engine.store.all_items()
    )
