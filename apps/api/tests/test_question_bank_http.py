"""HTTP QuestionBankQuery — Settings「题库」."""

from __future__ import annotations

from fastapi.testclient import TestClient

from ailos_api.content_runtime import reset_content_engine
from ailos_api.http_app import create_app


def setup_function() -> None:
    reset_content_engine()


def teardown_function() -> None:
    reset_content_engine()


def test_question_bank_query_returns_items_and_facets() -> None:
    client = TestClient(create_app())
    res = client.get("/queries/question-bank", params={"limit": 20})
    assert res.status_code == 200
    body = res.json()
    assert "items" in body
    assert "facets" in body
    assert "inventory_status" in body["facets"]
    assert "knowledge_points" in body["facets"]
    assert body["total"] >= 2
    assert len(body["items"]) >= 1
    row = body["items"][0]
    for key in (
        "content_item_id",
        "inventory_status",
        "pipeline_status",
        "source_layer",
        "stem",
        "attempt_summary",
    ):
        assert key in row
    assert "attempt_count" in row["attempt_summary"]


def test_question_bank_filter_published() -> None:
    client = TestClient(create_app())
    res = client.get(
        "/queries/question-bank",
        params={"inventory_status": "published", "limit": 50},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] >= 1
    assert all(i["inventory_status"] == "published" for i in body["items"])
