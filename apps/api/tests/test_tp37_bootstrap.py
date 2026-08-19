"""TP-37 — startup replay / settings hydrate / CORS whitelist."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.planning.planning_policy import reset_planning_policy
from ailos_domain.school.service import EVENT_EXAM_SCHEDULED
from fastapi.testclient import TestClient

from ailos_api.bootstrap import (
    cors_allow_origins,
    replay_events_into_runtimes,
    simulate_process_restart,
)
from ailos_api.emotion_runtime import reset_emotion_service
from ailos_api.event_store import get_event_store, reset_event_store
from ailos_api.http_app import create_app
from ailos_api.mistake_runtime import reset_mistake_runtime
from ailos_api.school_runtime import get_school_runtime, reset_school_runtime
from ailos_api.settings_runtime import reset_settings_runtime
from ailos_api.twin_runtime import reset_twin_runtime

STUDENT_A = str(STUDENT_A_ID)


def _client() -> TestClient:
    return TestClient(create_app())


def _cleanup_pollution() -> None:
    """Drop shared in-memory event log + runtimes so later suites stay isolated."""
    reset_event_store()
    reset_emotion_service()
    reset_school_runtime()
    reset_mistake_runtime()
    reset_settings_runtime()
    reset_twin_runtime()
    reset_planning_policy()


def test_cors_allow_origins_default_whitelist() -> None:
    prev = os.environ.get("AILOS_CORS_ORIGINS")
    os.environ.pop("AILOS_CORS_ORIGINS", None)
    try:
        origins = cors_allow_origins()
        assert "http://localhost:5173" in origins
        assert "http://localhost:5174" in origins
        assert "http://127.0.0.1:5173" in origins
        assert "http://127.0.0.1:5174" in origins
        assert "*" not in origins
    finally:
        if prev is None:
            os.environ.pop("AILOS_CORS_ORIGINS", None)
        else:
            os.environ["AILOS_CORS_ORIGINS"] = prev


def test_cors_127_loopback_origin_allowed_by_default() -> None:
    prev = os.environ.get("AILOS_CORS_ORIGINS")
    os.environ.pop("AILOS_CORS_ORIGINS", None)
    try:
        client = _client()
        res = client.get("/health", headers={"Origin": "http://127.0.0.1:5173"})
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == (
            "http://127.0.0.1:5173"
        )
    finally:
        if prev is None:
            os.environ.pop("AILOS_CORS_ORIGINS", None)
        else:
            os.environ["AILOS_CORS_ORIGINS"] = prev


def test_cors_non_whitelist_origin_rejected() -> None:
    prev = os.environ.get("AILOS_CORS_ORIGINS")
    os.environ["AILOS_CORS_ORIGINS"] = (
        "http://localhost:5173,http://localhost:5174"
    )
    try:
        client = _client()
        res = client.get(
            "/health",
            headers={"Origin": "https://evil.example"},
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") is None

        allowed = client.get(
            "/health",
            headers={"Origin": "http://localhost:5173"},
        )
        assert allowed.status_code == 200
        assert allowed.headers.get("access-control-allow-origin") == (
            "http://localhost:5173"
        )
    finally:
        if prev is None:
            os.environ.pop("AILOS_CORS_ORIGINS", None)
        else:
            os.environ["AILOS_CORS_ORIGINS"] = prev


def test_restart_replay_keeps_school_exam_query() -> None:
    """Write ExamScheduled → simulate restart → school-context still lists it."""
    prev = os.environ.get("AILOS_SKIP_DEMO_SEED")
    os.environ["AILOS_SKIP_DEMO_SEED"] = "1"
    try:
        reset_event_store()
        reset_school_runtime()
        client = _client()
        # Far future — must not perturb twin school_priority 48h window.
        at = (datetime.now(UTC) + timedelta(days=30)).replace(microsecond=0)
        res = client.post(
            "/commands",
            json={
                "command_type": "ScheduleExam",
                "student_id": STUDENT_A,
                "exam_type": "tp37_quiz",
                "at": at.isoformat().replace("+00:00", "Z"),
                "subjects": ["Mathematics"],
                "weight": 0.7,
            },
        )
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

        before = client.get(f"/queries/school-context?student_id={STUDENT_A}").json()
        exams_before = [
            e for e in before["exam_schedules"] if e.get("exam_type") == "tp37_quiz"
        ]
        assert len(exams_before) == 1

        simulate_process_restart()
        client2 = _client()
        after = client2.get(f"/queries/school-context?student_id={STUDENT_A}").json()
        exams_after = [
            e for e in after["exam_schedules"] if e.get("exam_type") == "tp37_quiz"
        ]
        assert len(exams_after) == 1
        assert exams_after[0]["exam_type"] == exams_before[0]["exam_type"]
        assert float(exams_after[0]["weight"]) == float(exams_before[0]["weight"])
    finally:
        _cleanup_pollution()
        if prev is None:
            os.environ.pop("AILOS_SKIP_DEMO_SEED", None)
        else:
            os.environ["AILOS_SKIP_DEMO_SEED"] = prev


def test_five_settings_survive_simulated_restart() -> None:
    """student_profile / planning / crawl / idle / site_source persist across rebuild."""
    if not os.environ.get("AILOS_DATABASE_URL", "").strip():
        return

    client = _client()
    client.post(
        "/commands",
        json={
            "command_type": "UpdatePlanningPolicy",
            "exam_priority_hours": 36,
            "homework_due_hours": 18,
        },
    )
    client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "enabled_subjects": ["Mathematics"],
            "target_exam": "shenzhen_zhongkao",
            "stage": "junior_7_9",
            "content_packs_enabled": ["sz_junior_math"],
            "weekly_budget_minutes": 510,
        },
    )
    client.post(
        "/commands",
        json={
            "command_type": "UpdateCrawlPolicy",
            "max_concurrent": 2,
            "request_interval_seconds": 7,
            "max_urls_per_run": 15,
            "enabled": True,
            "idle_windows": [
                {"start": "03:00", "end": "05:00", "label": "tp37_idle"}
            ],
            "fetcher_mode": "stub",
        },
    )
    add = client.post(
        "/commands",
        json={
            "command_type": "AddSiteSource",
            "name": "tp37-site",
            "base_url": "https://example.com/tp37",
            "enabled": True,
            "notes": "tp37",
        },
    )
    assert add.status_code == 200
    assert add.json()["status"] == "ok"

    before = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert before["planning_policy"]["exam_priority_hours"] == 36
    assert before["crawl_policy"]["max_concurrent"] == 2
    assert before["student_profile"]["target_exam"] == "shenzhen_zhongkao"

    sources_before = client.get("/queries/content-sources").json()["site_sources"]
    assert any(s.get("name") == "tp37-site" for s in sources_before)

    prev = os.environ.get("AILOS_SKIP_DEMO_SEED")
    os.environ["AILOS_SKIP_DEMO_SEED"] = "1"
    try:
        simulate_process_restart()
        client2 = _client()
        after = client2.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
        assert after["planning_policy"]["exam_priority_hours"] == 36
        assert after["planning_policy"]["homework_due_hours"] == 18
        assert after["crawl_policy"]["max_concurrent"] == 2
        assert after["crawl_policy"]["request_interval_seconds"] == 7
        assert after["crawl_policy"]["max_urls_per_run"] == 15
        assert after["student_profile"]["enabled_subjects"] == ["Mathematics"]
        assert after["student_profile"]["target_exam"] == "shenzhen_zhongkao"
        assert after["student_profile"]["stage"] == "junior_7_9"
        assert after["student_profile"]["content_packs_enabled"] == ["sz_junior_math"]
        idle_labels = [w.get("label") for w in after.get("idle_windows") or []]
        assert "tp37_idle" in idle_labels

        sources_after = client2.get("/queries/content-sources").json()["site_sources"]
        assert any(s.get("name") == "tp37-site" for s in sources_after)
    finally:
        if prev is None:
            os.environ.pop("AILOS_SKIP_DEMO_SEED", None)
        else:
            os.environ["AILOS_SKIP_DEMO_SEED"] = prev
        reset_planning_policy()
        reset_settings_runtime()


def test_replay_is_deterministic_twice() -> None:
    prev = os.environ.get("AILOS_SKIP_DEMO_SEED")
    os.environ["AILOS_SKIP_DEMO_SEED"] = "1"
    try:
        reset_event_store()
        reset_school_runtime()
        store = get_event_store()
        exam_id = str(uuid4())
        store.append(
            EventEnvelope.create(
                event_type=EVENT_EXAM_SCHEDULED,
                student_id=STUDENT_A_ID,
                producer_context="school",
                occurred_at=datetime(2026, 8, 17, 8, 0, tzinfo=UTC),
                payload={
                    "exam_id": exam_id,
                    "exam_type": "tp37_det",
                    "at": "2026-09-20T08:00:00+00:00",
                    "subjects": ["Mathematics"],
                    "weight": 0.4,
                },
            )
        )
        a = replay_events_into_runtimes(store)
        exams_a = {
            str(e.exam_id): e.exam_type
            for e in get_school_runtime().service.registry.exams.values()
        }
        b = replay_events_into_runtimes(store)
        exams_b = {
            str(e.exam_id): e.exam_type
            for e in get_school_runtime().service.registry.exams.values()
        }
        assert a["events_applied"] == b["events_applied"]
        assert exams_a == exams_b
        assert exams_a.get(exam_id) == "tp37_det"
    finally:
        _cleanup_pollution()
        if prev is None:
            os.environ.pop("AILOS_SKIP_DEMO_SEED", None)
        else:
            os.environ["AILOS_SKIP_DEMO_SEED"] = prev
