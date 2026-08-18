"""TP-36 — student_profile enum lock + UpdateStudentProfile rejection."""

from __future__ import annotations

from ailos_domain.fixtures import STUDENT_A_ID
from fastapi.testclient import TestClient

from ailos_api.http_app import create_app

STUDENT_A = str(STUDENT_A_ID)


def _client() -> TestClient:
    return TestClient(create_app())


def test_student_profile_options_query() -> None:
    client = _client()
    res = client.get("/queries/student-profile-options")
    assert res.status_code == 200
    body = res.json()
    subject_values = {o["value"] for o in body["subjects"]}
    assert subject_values == {
        "Mathematics",
        "Chinese",
        "English",
        "Physics",
        "Chemistry",
    }
    assert all("label" in o and o["label"] for o in body["subjects"])
    exam_values = {o["value"] for o in body["target_exams"]}
    assert exam_values == {"shenzhen_zhongkao", "guangdong_gaokao"}
    stage_values = {o["value"] for o in body["stages"]}
    assert stage_values == {"junior_7_9", "senior_10_12"}
    pack_values = {o["value"] for o in body["content_packs"]}
    assert pack_values == {"sz_junior_math"}
    assert body["subjects"][0]["label"] == "数学" or any(
        o["value"] == "Mathematics" and o["label"] == "数学" for o in body["subjects"]
    )


def test_update_rejects_illegal_enabled_subjects() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "enabled_subjects": ["数学"],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert body["payload"]["field"] == "enabled_subjects"
    assert "数学" in body["payload"]["illegal_values"]
    # Must not persist illegal value.
    q = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert "数学" not in q["student_profile"]["enabled_subjects"]


def test_update_rejects_illegal_target_exam() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "target_exam": "深圳中考",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert body["payload"]["field"] == "target_exam"
    assert "深圳中考" in body["payload"]["illegal_values"]


def test_update_rejects_illegal_stage() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "stage": "初中 7-9 年级",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert body["payload"]["field"] == "stage"


def test_update_rejects_illegal_content_pack() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "content_packs_enabled": ["深圳初中数学"],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert body["payload"]["field"] == "content_packs_enabled"
    assert "深圳初中数学" in body["payload"]["illegal_values"]


def test_update_accepts_legal_enums() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateStudentProfile",
            "student_id": STUDENT_A,
            "enabled_subjects": ["Mathematics"],
            "target_exam": "shenzhen_zhongkao",
            "stage": "junior_7_9",
            "content_packs_enabled": ["sz_junior_math"],
            "weekly_budget_minutes": 480,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    q = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert q["student_profile"]["enabled_subjects"] == ["Mathematics"]
    assert q["student_profile"]["target_exam"] == "shenzhen_zhongkao"
    assert q["student_profile"]["stage"] == "junior_7_9"
    assert q["student_profile"]["content_packs_enabled"] == ["sz_junior_math"]
    assert q["time_budget"]["weekly_budget_minutes"] == 480
