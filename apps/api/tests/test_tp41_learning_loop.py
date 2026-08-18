"""TP-41: real Goal → Next Action → Evidence → L4 Mastery/FSRS loop."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from ailos_api.bootstrap import simulate_process_restart
from ailos_api.content_runtime import reset_content_engine
from ailos_api.emotion_runtime import reset_emotion_service
from ailos_api.event_store import reset_event_store
from ailos_api.http_app import create_app
from ailos_api.mistake_runtime import reset_mistake_runtime
from ailos_api.school_runtime import reset_school_runtime
from ailos_api.twin_runtime import reset_twin_runtime

STUDENT_A = "11111111-1111-4111-8111-111111111111"
TRIAL_L4 = "ALG-QUAD-L4-vieta"


@pytest.fixture()
def client() -> TestClient:
    reset_event_store()
    reset_emotion_service()
    reset_school_runtime()
    reset_mistake_runtime()
    reset_content_engine()
    reset_twin_runtime()
    return TestClient(create_app())


def _create_goal(client: TestClient) -> dict:
    res = client.post(
        "/commands",
        json={
            "command_type": "CreateAndActivateGoal",
            "student_id": STUDENT_A,
            "domain_ids": [TRIAL_L4],
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_today_without_goal_is_set_goal(client: TestClient) -> None:
    body = client.get("/queries/today-view", params={"student_id": STUDENT_A}).json()
    assert body["active_goal"] is None
    action = body["next_action"]
    assert action["type"] == "set_goal"
    assert "先设定目标" in action["title"]
    start = client.post(
        "/commands",
        json={
            "command_type": "StartNextAction",
            "student_id": STUDENT_A,
            "plan_item_id": None,
        },
    )
    assert start.status_code == 400
    assert "CreateAndActivateGoal" in start.json()["detail"]


def test_vertical_loop_evidence_mastery_plan(client: TestClient) -> None:
    portrait = client.get(
        "/queries/knowledge-map", params={"student_id": STUDENT_A}
    ).json()["goal_portrait"]
    assert portrait["goal"]["title"] == "先设定目标"
    assert portrait["goal"]["goal_id"] == ""

    created = _create_goal(client)
    assert created["payload"]["mastery_touched"] is False
    goal_id = created["payload"]["goal_id"]

    before = client.get("/queries/trial-loop").json()
    assert before["active_goal"]["goal_id"] == goal_id
    assert before["mastery_states"] == []
    types_before_submit = list(before["event_types"])
    assert "GoalCreated" in types_before_submit
    assert "GoalActivated" in types_before_submit
    assert "ConstraintRecalculated" in types_before_submit
    assert "PlanGenerated" in types_before_submit

    start = client.post(
        "/commands",
        json={
            "command_type": "StartNextAction",
            "student_id": STUDENT_A,
            "plan_item_id": None,
        },
    )
    assert start.status_code == 200, start.text
    payload = start.json()["payload"]
    assert payload["mastery_touched"] is False
    attempt = payload["current_attempt"]
    assert attempt["grain"] == "l4"
    assert TRIAL_L4 in attempt["knowledge_point_ids"]
    assert "answer" not in attempt
    assert "answer_key" not in attempt

    mid = client.get("/queries/trial-loop").json()
    assert mid["mastery_states"] == []
    assert mid["current_attempt"]["assessment_id"] == attempt["assessment_id"]

    submit = client.post(
        "/commands",
        json={
            "command_type": "SubmitNextActionAnswer",
            "student_id": STUDENT_A,
            "assessment_id": attempt["assessment_id"],
            "item_id": attempt["item_id"],
            "response": "A",
        },
    )
    assert submit.status_code == 200, submit.text
    feedback = submit.json()["payload"]
    assert feedback["correct"] is True
    assert feedback["evidence_status"] == "committed"
    assert feedback["mastery_updated"] is True
    assert feedback["grain"] == "l4"
    assert feedback["l2_fallback"] is False
    assert feedback["next_action"] is not None
    audit = str(feedback["adaptation_audit"])
    assert audit.startswith("plan_adapted") or audit.startswith("no_adaptation")

    after = client.get("/queries/trial-loop").json()
    types_after = after["event_types"]
    assert types_after.count("EvidenceCreated") >= 1
    assert "MasteryUpdated" in types_after
    assert "ConstraintRecalculated" in types_after
    assert "PlanAdapted" in types_after or str(after["adaptation_audit"]).startswith(
        "no_adaptation"
    )
    evidence_events = types_after.count("EvidenceCreated")
    assert after["mastery_states"]
    row = after["mastery_states"][0]
    assert row["knowledge_point_id"] == TRIAL_L4
    assert row["grain"] == "l4"
    assert row["p_know"] != 0.3
    assert after["next_action"] is not None

    again = client.post(
        "/commands",
        json={
            "command_type": "SubmitNextActionAnswer",
            "student_id": STUDENT_A,
            "assessment_id": attempt["assessment_id"],
            "item_id": attempt["item_id"],
            "response": "A",
        },
    )
    assert again.status_code == 200
    assert again.json()["payload"]["idempotent"] is True
    assert (
        client.get("/queries/trial-loop").json()["event_types"].count("EvidenceCreated")
        == evidence_events
    )

    snapshot = client.get("/queries/trial-loop").json()
    prev_skip = os.environ.get("AILOS_SKIP_DEMO_SEED")
    try:
        simulate_process_restart()
        restarted = client.get("/queries/trial-loop").json()
        assert restarted["active_goal"]["goal_id"] == goal_id
        assert restarted["mastery_states"][0]["p_know"] == row["p_know"]
        assert restarted["plan"]["plan_id"] == snapshot["plan"]["plan_id"]
        assert restarted["event_types"].count("EvidenceCreated") == evidence_events
        assert restarted["event_types"].count("MasteryUpdated") == snapshot[
            "event_types"
        ].count("MasteryUpdated")
        assert restarted["event_types"].count("GoalCreated") == snapshot[
            "event_types"
        ].count("GoalCreated")
    finally:
        if prev_skip is None:
            os.environ.pop("AILOS_SKIP_DEMO_SEED", None)
        else:
            os.environ["AILOS_SKIP_DEMO_SEED"] = prev_skip


def test_wrong_answer_opens_unresolved_mistake(client: TestClient) -> None:
    _create_goal(client)
    start = client.post(
        "/commands",
        json={
            "command_type": "StartNextAction",
            "student_id": STUDENT_A,
            "plan_item_id": None,
        },
    )
    attempt = start.json()["payload"]["current_attempt"]
    submit = client.post(
        "/commands",
        json={
            "command_type": "SubmitNextActionAnswer",
            "student_id": STUDENT_A,
            "assessment_id": attempt["assessment_id"],
            "item_id": attempt["item_id"],
            "response": "B",
        },
    )
    assert submit.status_code == 200, submit.text
    feedback = submit.json()["payload"]
    assert feedback["correct"] is False
    assert feedback["mistake_id"]
    assert feedback["mistake_state"] != "Resolved"
    book = client.get("/queries/mistake-book", params={"student_id": STUDENT_A}).json()
    found = next(m for m in book["mistakes"] if m["id"] == feedback["mistake_id"])
    assert found["state"] != "Resolved"


def test_due_homework_suppresses_new(client: TestClient) -> None:
    due = (datetime.now(UTC) + timedelta(hours=2)).isoformat().replace("+00:00", "Z")
    hw = client.post(
        "/commands",
        json={
            "command_type": "CaptureHomework",
            "student_id": STUDENT_A,
            "photo_refs": ["mem://hw-tp41"],
            "due_at": due,
            "subject": "Mathematics",
        },
    )
    assert hw.status_code == 200, hw.text
    _create_goal(client)
    today = client.get("/queries/today-view", params={"student_id": STUDENT_A}).json()
    action = today["next_action"]
    assert action["type"] != "New"
    blob = action["title"] + action["rationale"] + action["type"]
    assert action["type"] in {"Homework", "set_goal"} or "作业" in blob
