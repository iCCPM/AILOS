"""TP-43: ops templates, secrets hygiene, local backup/restore reconcile, smoke E2E."""

from __future__ import annotations

import os
import re
import stat
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from ailos_domain.events import EventEnvelope, PostgresEventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.testing.pg_guard import PgGuardError, database_name
from fastapi.testclient import TestClient

from ailos_api.backup_restore import (
    backup,
    create_restore_database,
    drop_restore_database,
    postgres_status,
    reconcile,
    restore,
    snapshot_for_reconcile,
)
from ailos_api.content_runtime import reset_content_engine
from ailos_api.emotion_runtime import reset_emotion_service
from ailos_api.event_store import reset_event_store
from ailos_api.http_app import create_app
from ailos_api.mistake_runtime import reset_mistake_runtime
from ailos_api.school_runtime import reset_school_runtime
from ailos_api.twin_runtime import reset_twin_runtime

REPO = Path(__file__).resolve().parents[3]
OPS = REPO / "ops"
STUDENT_A = str(STUDENT_A_ID)
SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|BEGIN (OPENSSH |RSA )?PRIVATE KEY|postgres://[^:]+:[^:@\s]{8,}@)",
)


def _dsn() -> str | None:
    return os.environ.get("AILOS_DATABASE_URL", "").strip() or None


def test_ops_templates_bind_loopback_and_https() -> None:
    nginx = (OPS / "nginx" / "ailos.conf").read_text(encoding="utf-8")
    unit = (OPS / "systemd" / "ailos-api.service").read_text(encoding="utf-8")
    assert "listen 443" in nginx
    assert "server 127.0.0.1:8000" in nginx
    assert "listen 8000" not in nginx
    assert "--host 127.0.0.1" in unit
    assert "Restart=always" in unit
    assert "/etc/ailos/ailos.env" in unit
    env = (OPS / "env.example").read_text(encoding="utf-8")
    assert "CHANGE_ME" in env
    assert "YOUR_DOMAIN" in env
    assert "*" not in env.split("AILOS_CORS_ORIGINS", 1)[1].splitlines()[0]


def test_ops_tree_has_no_secrets_or_certs() -> None:
    leaked: list[str] = []
    for path in OPS.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() in {".pem", ".key", ".crt"}:
            leaked.append(str(path.relative_to(REPO)))
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if SECRET_RE.search(text):
            leaked.append(str(path.relative_to(REPO)))
    assert leaked == []
    rollback = (OPS / "rollback.md").read_text(encoding="utf-8")
    assert "DELETE FROM learning_event" in rollback
    assert "禁止" in rollback
    assert (OPS / "trial_acceptance.md").is_file()
    assert (OPS / "backup.sh").is_file()
    assert (OPS / "restore.sh").is_file()
    assert (OPS / "healthcheck.sh").is_file()


def test_health_reports_postgres_without_dsn_leak() -> None:
    from ailos_api import health

    body = health()
    assert body["status"] == "ok"
    assert "postgres" in body
    blob = str(body)
    assert "postgresql://" not in blob
    dsn = _dsn()
    if dsn:
        assert body["postgres"] == "ok"
        assert postgres_status(dsn) == "ok"


def test_restore_refuses_non_test_database() -> None:
    archive = Path(".")
    with pytest.raises(PgGuardError, match="ailos"):
        restore(
            archive,
            "postgresql://ailos:CHANGE_ME@127.0.0.1:5432/ailos",
            upload_dir=Path("."),
        )


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_backup_restore_reconcile_on_isolated_temp_db(tmp_path: Path) -> None:
    dsn = _dsn()
    assert dsn is not None
    assert database_name(dsn).startswith("ailos_test_")
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    photo = uploads / "img-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.jpg"
    photo.write_bytes(b"\xff\xd8fake-jpeg-bytes")
    (uploads / "img-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.path").write_text(
        photo.name, encoding="utf-8"
    )
    event_id = uuid4()
    evidence_id = uuid4()
    mistake_id = uuid4()
    store = PostgresEventStore(dsn)
    try:
        store.append(
            EventEnvelope.create(
                event_type="EvidenceCreated",
                student_id=STUDENT_A_ID,
                producer_context="tp43-backup",
                payload={"evidence_id": str(evidence_id), "status": "committed"},
                event_id=event_id,
                occurred_at=datetime(2026, 8, 18, 12, 0, tzinfo=UTC),
            )
        )
    finally:
        store.close()
    import psycopg

    with psycopg.connect(dsn) as conn:
        conn.execute(
            """
            INSERT INTO evidence (
                evidence_id, student_id, event_ids, knowledge_point_ids,
                competency, type, polarity, weight, validity, confidence,
                status, algorithm, created_at
            ) VALUES (
                %s, %s, %s, %s,
                'recall', 'answer', 'positive', 1.0, '{}'::jsonb, 1.0,
                'committed', 'bkt', %s
            )
            """,
            (
                evidence_id,
                STUDENT_A_ID,
                [event_id],
                ["ALG-QUAD-L4-vieta"],
                datetime(2026, 8, 18, 12, 0, tzinfo=UTC),
            ),
        )
        conn.execute(
            """
            INSERT INTO mistake (
                id, student_id, image_ref, state, last_event_id, kp_ids
            ) VALUES (%s, %s, %s, 'Detected', %s, %s)
            """,
            (
                mistake_id,
                STUDENT_A_ID,
                "img-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                event_id,
                ["ALG-QUAD-L4-vieta"],
            ),
        )
        conn.commit()
    before = snapshot_for_reconcile(dsn, uploads)
    archive = backup(dsn, upload_dir=uploads, out_root=tmp_path / "backups")
    assert archive.name.startswith("ailos-")
    assert (archive / "SHA256SUMS").is_file()
    assert (archive / "MANIFEST.json").is_file()
    sums = (archive / "SHA256SUMS").read_text(encoding="utf-8")
    assert "MANIFEST.json" in sums
    admin = os.environ.get("AILOS_DATABASE_URL_DEV", "").strip() or dsn
    restore_name = ""
    try:
        restore_name, restore_dsn = create_restore_database(admin)
        assert restore_name.startswith("ailos_test_")
        restore_uploads = tmp_path / "restore-uploads"
        restore(archive, restore_dsn, upload_dir=restore_uploads)
        after = snapshot_for_reconcile(restore_dsn, restore_uploads)
        report = reconcile(before, after)
        assert report["ok"] is True, report
        assert str(event_id) in after["event_ids"]
        assert str(evidence_id) in after["evidence_ids"]
        assert str(mistake_id) in after["mistake_ids"]
    finally:
        if restore_name:
            drop_restore_database(admin, restore_name)


def test_tp43_local_smoke_e2e_goal_evidence() -> None:
    """Deploy-time smoke: same vertical chain as TP-41, local TestClient."""
    reset_event_store()
    reset_emotion_service()
    reset_school_runtime()
    reset_mistake_runtime()
    reset_content_engine()
    reset_twin_runtime()
    client = TestClient(create_app())
    created = client.post(
        "/commands",
        json={"command_type": "CreateAndActivateGoal", "student_id": STUDENT_A},
    )
    assert created.status_code == 200, created.text
    start = client.post(
        "/commands",
        json={
            "command_type": "StartNextAction",
            "student_id": STUDENT_A,
            "plan_item_id": None,
        },
    )
    assert start.status_code == 200, start.text
    attempt = start.json()["payload"]["current_attempt"]
    answer = client.post(
        "/commands",
        json={
            "command_type": "SubmitNextActionAnswer",
            "student_id": STUDENT_A,
            "assessment_id": attempt["assessment_id"],
            "item_id": attempt["item_id"],
            "response": "A",
        },
    )
    assert answer.status_code == 200, answer.text
    loop = client.get("/queries/trial-loop").json()
    assert "EvidenceCreated" in loop["event_types"]
    assert loop["mastery_states"]
    health = client.get("/health").json()
    assert health["status"] == "ok"


def test_scripts_are_operator_entrypoints() -> None:
    backup_sh = (OPS / "backup.sh").read_text(encoding="utf-8")
    restore_sh = (OPS / "restore.sh").read_text(encoding="utf-8")
    health_sh = (OPS / "healthcheck.sh").read_text(encoding="utf-8")
    assert "python" in backup_sh and "backup_restore" in backup_sh
    assert "restore" in restore_sh
    assert "/health" in health_sh
    if os.name != "nt":
        mode = stat.S_IMODE((OPS / "backup.sh").stat().st_mode)
        assert mode & stat.S_IXUSR
