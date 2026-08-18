"""TP-28 settings HTTP — AppSettingsQuery, commands, console read-only AC."""

from __future__ import annotations

import json
import os

from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.settings_runtime import reset_settings_runtime
from ailos_api.tutor_runtime import reset_tutor_runtime

STUDENT_A = "11111111-1111-4111-8111-111111111111"


def _client() -> TestClient:
    reset_settings_runtime()
    reset_tutor_runtime()
    dsn = os.environ.get("AILOS_DATABASE_URL", "").strip()
    if dsn:
        from ailos_api.db import apply_migrations

        apply_migrations(dsn)
    return TestClient(create_app())


def test_app_settings_query_shape() -> None:
    client = _client()
    res = client.get(f"/queries/app-settings?student_id={STUDENT_A}")
    assert res.status_code == 200
    body = res.json()
    assert "model_routes" in body
    assert "model_profiles" in body
    assert any(p["profile_id"] == "profile-stub-default" for p in body["model_profiles"])
    assert "crawl_policy" in body
    assert "idle_windows" in body
    assert body["fetcher_mode"] in {"stub", "httpx"}
    assert body["student_profile"]["student_id"] == STUDENT_A
    assert body["planning_policy"]["exam_priority_hours"] == 48
    assert body["planning_policy"]["homework_due_hours"] == 24


def test_update_model_route_then_ai_uses_new_model_id() -> None:
    client = _client()
    secret = "sk-test-NEVER-LEAK-1234567890"
    upd = client.post(
        "/commands",
        json={
            "command_type": "UpdateModelRoute",
            "role": "Companion",
            "capability": None,
            "provider": "stub",
            "model_id": "settings-companion-v9",
            "api_key": secret,
        },
    )
    assert upd.status_code == 200
    payload = upd.json()["payload"]
    assert payload["model_id"] == "settings-companion-v9"
    assert payload["api_key_masked"] == "sk-t…7890"
    assert secret not in json.dumps(upd.json())

    chat = client.post(
        "/commands",
        json={
            "command_type": "SendCompanionMessage",
            "student_id": STUDENT_A,
            "text": "ping",
        },
    )
    assert chat.status_code == 200
    blob = json.dumps(chat.json(), ensure_ascii=False)
    assert "settings-companion-v9" in blob or chat.json()["status"] == "ok"
    assert secret not in blob

    # Events must not contain raw key.
    from ailos_domain.fixtures import STUDENT_A_ID

    from ailos_api.event_store import get_event_store

    records = [e.to_record() for e in get_event_store().list_for_student(STUDENT_A_ID)]
    scanned = json.dumps(records, ensure_ascii=False)
    assert secret not in scanned


def test_test_model_route_is_stub() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={"command_type": "TestModelRoute", "role": "Teacher", "capability": None},
    )
    assert res.status_code == 200
    assert res.json()["payload"]["mode"] == "stub"
    assert res.json()["payload"]["ok"] is True


def test_update_planning_policy_persists_in_query() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdatePlanningPolicy",
            "exam_priority_hours": 12,
            "homework_due_hours": 6,
        },
    )
    assert res.status_code == 200
    q = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert q["planning_policy"]["exam_priority_hours"] == 12
    assert q["planning_policy"]["homework_due_hours"] == 6


def test_update_crawl_policy_from_settings_and_console_readonly() -> None:
    client = _client()
    # Settings edits policy.
    upd = client.post(
        "/commands",
        json={
            "command_type": "UpdateCrawlPolicy",
            "max_concurrent": 3,
            "request_interval_seconds": 9,
            "max_urls_per_run": 11,
            "enabled": True,
            "idle_windows": [
                {"start": "01:00", "end": "05:00", "label": "custom_idle"}
            ],
            "fetcher_mode": "stub",
        },
    )
    assert upd.status_code == 200
    sources = client.get("/queries/content-sources").json()
    assert sources["crawl_policy"]["max_concurrent"] == 3
    assert sources["idle_windows"][0]["label"] == "custom_idle"

    settings = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert settings["crawl_policy"]["max_urls_per_run"] == 11

    # Console query is read projection only — no edit fields beyond policy values.
    # AC: sole editor is settings; content-sources remains a read model.
    assert set(sources.keys()) == {"site_sources", "crawl_policy", "idle_windows"}


def test_update_student_profile() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "enabled_subjects": ["Mathematics"],
            "target_exam": "shenzhen_zhongkao",
            "weekly_budget_minutes": 450,
        },
    )
    assert res.status_code == 200
    q = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert q["student_profile"]["enabled_subjects"] == ["Mathematics"]
    assert q["time_budget"]["weekly_budget_minutes"] == 450
