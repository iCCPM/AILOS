"""TP-22: Mistake book HTTP + OpenMistake."""

from __future__ import annotations

from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.mistake_runtime import reset_mistake_runtime


def _client() -> TestClient:
    reset_mistake_runtime()
    return TestClient(create_app())


def test_mistake_book_query_shape() -> None:
    client = _client()
    res = client.get(
        "/queries/mistake-book",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "student_profile" in body
    assert "mistakes" in body
    assert len(body["mistakes"]) >= 1
    row = body["mistakes"][0]
    for key in (
        "id",
        "student_id",
        "source_attempt_id",
        "image_ref",
        "ocr_text",
        "error_type",
        "root_family",
        "kp_ids",
        "state",
        "pattern_id",
        "last_event_id",
    ):
        assert key in row
    # Taxonomy: root_family must be one of the 5 families when present
    families = {None, "Conceptual", "Calculation", "Reading", "Strategy", "Transfer"}
    for m in body["mistakes"]:
        assert m["root_family"] in families


def test_open_mistake_command() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "OpenMistake",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "mistake_id": "22222222-2222-4222-8222-222222222201",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["payload"]["opened"] is True
    assert body["payload"]["mastery_touched"] is False
