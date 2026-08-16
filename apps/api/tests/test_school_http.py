"""TP-23: School Context HTTP + CaptureMistakePhoto upload → OCR Stub."""

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.mistake_runtime import reset_mistake_runtime
from ailos_api.school_runtime import reset_school_runtime
from ailos_api.twin_runtime import reset_twin_runtime


def _client(tmp_path: Path) -> TestClient:
    os.environ["AILOS_UPLOAD_DIR"] = str(tmp_path / "uploads")
    reset_school_runtime()
    reset_mistake_runtime()
    reset_twin_runtime()
    return TestClient(create_app())


def test_school_context_query_shape(tmp_path: Path) -> None:
    client = _client(tmp_path)
    res = client.get(
        "/queries/school-context",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    )
    assert res.status_code == 200
    body = res.json()
    for key in (
        "student_profile",
        "school_calendar",
        "exam_schedules",
        "homework_items",
        "homework_queue",
        "planning_priority",
        "class_schedule_sync",
    ):
        assert key in body
    cal = body["school_calendar"]
    assert set(cal.keys()) == {"year", "region", "days"}
    assert body["class_schedule_sync"]["status"] == "architecture_placeholder"
    assert len(body["exam_schedules"]) >= 1
    exam = body["exam_schedules"][0]
    for key in ("id", "student_id", "exam_type", "at", "subjects", "weight"):
        assert key in exam


def test_schedule_exam_within_48h_sets_school_priority(tmp_path: Path) -> None:
    """AC: 考试 48h 内系统新课让路 — real exam_schedule drives planning_priority."""
    client = _client(tmp_path)
    at = "2026-08-17T12:00:00Z"
    res = client.post(
        "/commands",
        json={
            "command_type": "ScheduleExam",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "exam_type": "midterm",
            "at": at,
            "subjects": ["Mathematics"],
            "weight": 0.9,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    school = client.get(
        "/queries/school-context",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    ).json()
    assert school["planning_priority"]["exam_within_48h"] is True
    assert school["planning_priority"]["suppress_unrelated_new_lessons"] is True
    assert school["planning_priority"]["nearest_exam_id"]
    # Plan-item suppression for real ExamSchedule is covered in domain
    # test_school_context (AC: 考试 48h 内系统新课让路).


def test_upload_and_capture_mistake_photo_runs_ocr(tmp_path: Path) -> None:
    client = _client(tmp_path)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    )
    up = client.post(
        "/uploads/images",
        json={
            "data_base64": base64.b64encode(png_bytes).decode("ascii"),
            "filename": "mistake.png",
            "content_type": "image/png",
        },
    )
    assert up.status_code == 200
    image_ref = up.json()["image_ref"]
    assert image_ref.startswith("img-")
    stored = Path(os.environ["AILOS_UPLOAD_DIR"])
    assert any(stored.glob(f"{image_ref}.*"))

    cap = client.post(
        "/commands",
        json={
            "command_type": "CaptureMistakePhoto",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "image_ref": image_ref,
            "subject": "Mathematics",
        },
    )
    assert cap.status_code == 200
    body = cap.json()
    assert body["status"] == "ok"
    assert body["payload"]["image_ref"] == image_ref
    assert body["payload"]["mastery_touched"] is False
    assert body["payload"]["ocr"]["ocr_committed"] is True
    assert body["payload"]["mistake"]["image_ref"] == image_ref
    assert body["payload"]["mistake"]["ocr_text"]

    book = client.get(
        "/queries/mistake-book",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    ).json()
    assert any(m["image_ref"] == image_ref for m in book["mistakes"])


def test_capture_homework_due_sets_school_priority(tmp_path: Path) -> None:
    """TP-29: real homework_item due → planning_priority.homework_due_or_imminent."""
    client = _client(tmp_path)
    # SchoolRuntime as_of = 2026-08-16T12:00Z — due within horizon.
    due = "2026-08-16T18:00:00Z"
    res = client.post(
        "/commands",
        json={
            "command_type": "CaptureHomework",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "photo_refs": ["img-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"],
            "due_at": due,
            "subject": "Mathematics",
        },
    )
    assert res.status_code == 200
    school = client.get(
        "/queries/school-context",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    ).json()
    pri = school["planning_priority"]
    assert pri["homework_due_or_imminent"] is True
    assert pri["suppress_unrelated_new_lessons"] is True
    assert pri["nearest_homework_id"]
    assert pri["nearest_homework_id"].startswith("homework:")
    assert "2.homework" in pri["priority_rank_note"]


def test_capture_homework_command(tmp_path: Path) -> None:
    client = _client(tmp_path)
    due = (datetime.now(UTC) + timedelta(days=1)).isoformat().replace("+00:00", "Z")
    res = client.post(
        "/commands",
        json={
            "command_type": "CaptureHomework",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "photo_refs": ["img-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"],
            "due_at": due,
            "subject": "Mathematics",
        },
    )
    assert res.status_code == 200
    item = res.json()["payload"]["homework_item"]
    assert item["photo_refs"] == ["img-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"]
    assert item["parsed"] is False
    school = client.get(
        "/queries/school-context",
        params={"student_id": "11111111-1111-4111-8111-111111111111"},
    ).json()
    assert len(school["homework_items"]) >= 1
    assert len(school["homework_queue"]) >= 1
