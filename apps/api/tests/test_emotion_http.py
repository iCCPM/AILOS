"""TP-24 EmotionState HTTP — query + behavior/hybrid commands."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ailos_api.emotion_runtime import reset_emotion_service
from ailos_api.http_app import create_app
from ailos_domain.fixtures import STUDENT_A_ID


@pytest.fixture()
def client() -> TestClient:
    reset_emotion_service()
    return TestClient(create_app())


def test_emotion_state_query_schema_keys(client: TestClient) -> None:
    res = client.get(
        "/queries/emotion-state",
        params={"student_id": str(STUDENT_A_ID)},
    )
    assert res.status_code == 200
    body = res.json()
    assert "emotion_state" in body
    state = body["emotion_state"]
    assert set(state) == {
        "student_id",
        "confidence",
        "frustration",
        "anxiety",
        "boredom",
        "engagement",
        "source",
        "ai_proposal",
        "updated_at",
        "last_event_id",
    }
    assert state["student_id"] == str(STUDENT_A_ID)
    assert state["source"] == "rule"


def test_commit_emotion_proposal_without_evidence_rejected(client: TestClient) -> None:
    before = client.get(
        "/queries/emotion-state",
        params={"student_id": str(STUDENT_A_ID)},
    ).json()["emotion_state"]
    res = client.post(
        "/commands",
        json={
            "command_type": "CommitEmotionProposal",
            "student_id": str(STUDENT_A_ID),
            "proposal": {"anxiety": 0.95},
            "behavior_event_ids": [],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "rejected"
    after = client.get(
        "/queries/emotion-state",
        params={"student_id": str(STUDENT_A_ID)},
    ).json()["emotion_state"]
    assert after["anxiety"] == before["anxiety"]
    assert after["ai_proposal"] is None


def test_apply_behavior_then_anxiety_visible(client: TestClient) -> None:
    res = client.post(
        "/commands",
        json={
            "command_type": "ApplyEmotionBehavior",
            "student_id": str(STUDENT_A_ID),
            "signals": ["exam_48h_skip_summative", "exam_48h_skip_summative"],
            "behavior_event_ids": [str(uuid4())],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    state = body["payload"]["emotion_state"]
    assert state["anxiety"] > 0.5
    assert "load_reduction" in body["payload"]
