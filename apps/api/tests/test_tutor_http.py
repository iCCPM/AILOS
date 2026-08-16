"""TP-19: FastAPI companion/tutor HTTP slice."""

from __future__ import annotations

from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.tutor_runtime import reset_tutor_runtime


def _client() -> TestClient:
    reset_tutor_runtime()
    return TestClient(create_app())


def test_health_via_http() -> None:
    client = _client()
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_companion_chat_query_shape() -> None:
    client = _client()
    res = client.get(
        "/queries/companion-chat",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "student_profile" in body
    assert "interactions" in body
    assert body["student_profile"]["student_id"] == (
        "11111111-1111-4111-8111-111111111111"
    )


def test_send_companion_message_returns_reply_without_mastery() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "SendCompanionMessage",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "text": "我有点累",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["payload"]["mastery_touched"] is False
    assert body["payload"]["text"]


def test_request_teaching_mastery_not_touched() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "RequestTeaching",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "topic": "求根公式",
            "knowledge_point_ids": ["ALG-QUAD-L4-formula"],
        },
    )
    assert res.status_code == 200
    payload = res.json()["payload"]
    assert payload["mastery_touched"] is False
    assert payload["evidence_created"] is False
    assert payload["modality"] == "text"


def test_request_exam_item_prefers_bank() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "RequestExamItem",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "knowledge_point_ids": ["ALG-QUAD-L4-formula"],
            "competency": "apply",
        },
    )
    assert res.status_code == 200
    payload = res.json()["payload"]
    assert payload["source"] == "bank"
    assert payload["question"]["status"] == "published"
    assert payload["counts_as_evidence"] is False
