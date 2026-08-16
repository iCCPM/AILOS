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


def test_companion_chat_query_includes_student_and_assistant_turns() -> None:
    """Refresh must show both student prompt.text and model reply."""
    client = _client()
    student = "11111111-1111-4111-8111-111111111111"
    sent = client.post(
        "/commands",
        json={
            "command_type": "SendCompanionMessage",
            "student_id": student,
            "text": "我叫小明",
        },
    )
    assert sent.status_code == 200
    assert sent.json()["status"] == "ok"

    q = client.get("/queries/companion-chat", params={"student_id": student})
    assert q.status_code == 200
    lines = q.json()["interactions"]
    speakers = [str(ev["payload"].get("speaker")) for ev in lines]
    texts = [str(ev["payload"].get("text") or "") for ev in lines]
    assert "student" in speakers
    assert "redmancy" in speakers
    assert any("小明" in t for t in texts)
    # Student line precedes its assistant reply for the same turn.
    first_student = next(i for i, s in enumerate(speakers) if s == "student")
    first_asst = next(
        i for i, s in enumerate(speakers) if s == "redmancy" and i > first_student
    )
    assert first_asst > first_student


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
