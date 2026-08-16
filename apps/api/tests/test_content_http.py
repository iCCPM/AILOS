"""TP-21 Content Engine HTTP — site sources + crawl_policy (offline)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ailos_api.content_runtime import reset_content_engine
from ailos_api.http_app import create_app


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
