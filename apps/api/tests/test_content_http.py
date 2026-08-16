"""TP-21/26 Content Engine HTTP — sources, progress, discovery (offline stub)."""

from __future__ import annotations

from datetime import UTC, datetime, time

import pytest
from fastapi.testclient import TestClient

from ailos_api.content_runtime import get_content_engine, reset_content_engine
from ailos_api.http_app import create_app
from ailos_domain.content import CrawlPolicy, IdleWindow, TaggingInput


@pytest.fixture()
def client() -> TestClient:
    reset_content_engine()
    return TestClient(create_app())


def test_content_sources_query_shape(client: TestClient) -> None:
    res = client.get("/queries/content-sources")
    assert res.status_code == 200
    body = res.json()
    assert "site_sources" in body
    assert "crawl_policy" in body
    assert "idle_windows" in body
    policy = body["crawl_policy"]
    assert policy["max_concurrent"] == 1
    assert policy["request_interval_seconds"] == 5.0
    assert policy["enabled"] is True


def test_add_and_remove_site_source(client: TestClient) -> None:
    add = client.post(
        "/commands",
        json={
            "command_type": "AddSiteSource",
            "name": "fixture-math",
            "base_url": "https://fixtures.ailos.local/math",
        },
    )
    assert add.status_code == 200
    payload = add.json()["payload"]
    sid = payload["id"]
    listed = client.get("/queries/content-sources").json()["site_sources"]
    assert any(s["id"] == sid for s in listed)

    rem = client.post(
        "/commands",
        json={"command_type": "RemoveSiteSource", "site_source_id": sid},
    )
    assert rem.status_code == 200
    listed2 = client.get("/queries/content-sources").json()["site_sources"]
    assert all(s["id"] != sid for s in listed2)


def test_ingest_paste_stays_ingested_not_published(client: TestClient) -> None:
    res = client.post(
        "/commands",
        json={
            "command_type": "IngestContentPaste",
            "text": "一元二次方程题干\n答案: 1\n",
            "source_url": "https://fixtures.ailos.local/paste",
            "source_layer": "internet",
        },
    )
    assert res.status_code == 200
    item = res.json()["payload"]
    assert item["pipeline_status"] == "ingested"
    assert item["source_url"] == "https://fixtures.ailos.local/paste"


def test_update_crawl_policy(client: TestClient) -> None:
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateCrawlPolicy",
            "max_concurrent": 2,
            "request_interval_seconds": 1.0,
        },
    )
    assert res.status_code == 200
    policy = res.json()["payload"]
    assert policy["max_concurrent"] == 2
    assert policy["request_interval_seconds"] == 1.0
    q = client.get("/queries/content-sources").json()["crawl_policy"]
    assert q["max_concurrent"] == 2


def test_discover_candidates_not_in_registry_until_confirm(client: TestClient) -> None:
    """AC: 发现候选不确认不入注册表."""
    before = client.get("/queries/content-sources").json()["site_sources"]
    assert before == []

    disc = client.post(
        "/commands",
        json={
            "command_type": "DiscoverSiteSources",
            "query": "初中数学真题",
            "limit": 2,
        },
    )
    assert disc.status_code == 200
    payload = disc.json()["payload"]
    assert payload["provider"] == "stub"
    assert len(payload["candidates"]) >= 1
    assert payload["site_source_count"] == 0

    listed = client.get("/queries/content-sources").json()["site_sources"]
    assert listed == []

    buf = client.get("/queries/site-discovery").json()
    assert len(buf["candidates"]) >= 1
    assert buf["provider"] == "stub"
    discovery_id = buf["candidates"][0]["id"]

    # Still not in registry
    assert client.get("/queries/content-sources").json()["site_sources"] == []

    conf = client.post(
        "/commands",
        json={
            "command_type": "ConfirmDiscoveredSiteSource",
            "discovery_id": discovery_id,
        },
    )
    assert conf.status_code == 200
    registered = client.get("/queries/content-sources").json()["site_sources"]
    assert any(s["id"] == conf.json()["payload"]["id"] for s in registered)
    # Candidate removed from buffer after confirm
    remaining_ids = {
        c["id"] for c in client.get("/queries/site-discovery").json()["candidates"]
    }
    assert discovery_id not in remaining_ids


def test_content_progress_reconciles_with_store_and_fetch_log(
    client: TestClient,
) -> None:
    """AC: 进度数字与 crawl_fetch_log / content_item 聚合一致（对账）."""
    engine = get_content_engine()
    engine.set_idle_windows(
        (IdleWindow(start=time(0, 0), end=time(23, 59), label="all_day"),)
    )
    engine.set_crawl_policy(
        CrawlPolicy(
            max_concurrent=1,
            request_interval_seconds=0,
            max_urls_per_run=10,
            enabled=True,
        )
    )
    engine.add_site_source(
        name="fixtures", base_url="https://fixtures.ailos.local/math"
    )
    # Paste one ingested item (unknown kind until parsed)
    engine.ingest_paste(text="开放题\n答案: 1\n", source_url="https://x/paste")
    # Crawl fixtures → ingest + publish with tags so kinds appear
    tagging = TaggingInput(
        l2_id="ALG-QUAD",
        l4_id="ALG-QUAD-L4-vieta",
        competency="apply",
        skill_ids=("bloom-apply",),
    )
    now = datetime(2026, 8, 16, 3, 0, tzinfo=UTC)
    engine.crawl_and_ingest(now=now, default_tagging=tagging)

    # Direct store / log aggregates
    items = engine.store.all_items()
    logs = engine.scheduler.fetch_log if engine.scheduler else []
    expected_status: dict[str, int] = {}
    expected_subject: dict[str, int] = {}
    expected_kind: dict[str, int] = {}
    for item in items:
        expected_status[item.pipeline_status.value] = (
            expected_status.get(item.pipeline_status.value, 0) + 1
        )
        expected_subject[item.subject] = expected_subject.get(item.subject, 0) + 1
        if item.parsed is None:
            kind = "unknown"
        else:
            kind = str(item.parsed.spec.get("kind") or "unknown")
        expected_kind[kind] = expected_kind.get(kind, 0) + 1

    res = client.get("/queries/content-progress?recent_n=50")
    assert res.status_code == 200
    body = res.json()
    assert body["site_source_count"] == len(engine.list_site_sources())
    assert body["item_count"] == len(items)
    assert body["by_pipeline_status"] == dict(sorted(expected_status.items()))
    assert body["by_subject"] == dict(sorted(expected_subject.items()))
    assert body["by_item_kind"] == dict(sorted(expected_kind.items()))
    assert len(body["recent_fetch_logs"]) == len(logs)
    # Schema §4b keys present on each log row
    for row in body["recent_fetch_logs"]:
        assert set(row.keys()) >= {
            "id",
            "site_source_id",
            "url",
            "started_at",
            "finished_at",
            "status",
            "detail",
            "content_item_id",
        }
