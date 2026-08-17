"""TP-20: Twin / Today / Knowledge-map HTTP + red-buffer Next Action."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ailos_api.emotion_runtime import reset_emotion_service
from ailos_api.http_app import create_app
from ailos_api.twin_runtime import reset_twin_runtime

STUDENT_A = "11111111-1111-4111-8111-111111111111"


@pytest.fixture()
def client() -> TestClient:
    reset_emotion_service()
    reset_twin_runtime()
    from ailos_api.school_runtime import reset_school_runtime

    reset_school_runtime()
    return TestClient(create_app())


def test_twin_panel_query_schema_keys(client: TestClient) -> None:
    res = client.get("/queries/twin-panel", params={"student_id": STUDENT_A})
    assert res.status_code == 200
    body = res.json()
    for key in (
        "student_profile",
        "twin_state",
        "emotion_state",
        "mastery_states",
        "mastery_competencies",
        "goal_portrait",
    ):
        assert key in body
    twin = body["twin_state"]
    assert twin["payload"]["constraint"]["is_drum"] is True
    assert twin["payload"]["decision"] is not None
    # No gamification keys
    raw = str(body)
    assert "points" not in raw
    assert "badge" not in raw
    assert "checkin" not in raw
    assert "mastery_percent" not in raw


def test_today_view_next_action_from_ccpm_skips_new_on_red(client: TestClient) -> None:
    res = client.get("/queries/today-view", params={"student_id": STUDENT_A})
    assert res.status_code == 200
    body = res.json()
    assert "next_action" in body
    action = body["next_action"]
    assert action is not None
    # Red forgetting buffer → Recall, not ChainLearn/New
    assert action["type"] != "New"
    buffers = body["twin_state"]["payload"]["buffers"]
    forgetting = next(b for b in buffers if b["buffer_type"] == "Forgetting")
    assert forgetting["color"] == "Red"
    assert "红缓冲" in action["rationale"] or action["type"] == "Recall"


def test_knowledge_map_query_full_shape(client: TestClient) -> None:
    res = client.get("/queries/knowledge-map", params={"student_id": STUDENT_A})
    assert res.status_code == 200
    body = res.json()
    for key in (
        "student_profile",
        "knowledge_points",
        "knowledge_edges",
        "skills",
        "knowledge_point_skills",
        "mastery_states",
        "mastery_competencies",
        "goal_portrait",
    ):
        assert key in body
    assert len(body["goal_portrait"]["panorama"]) == 6
    assert body["goal_portrait"]["anxiety_threshold"] == 0.55


def test_start_next_action_command(client: TestClient) -> None:
    today = client.get("/queries/today-view", params={"student_id": STUDENT_A}).json()
    plan_item_id = today["next_action"]["plan_item_id"]
    res = client.post(
        "/commands",
        json={
            "command_type": "StartNextAction",
            "student_id": STUDENT_A,
            "plan_item_id": plan_item_id,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["payload"]["started"] is True
    assert body["payload"]["mastery_touched"] is False
