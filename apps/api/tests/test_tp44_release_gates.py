"""TP-44: publish persistence, restart consistency, restore guard, umask."""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from ailos_domain.content.publish_p1_pack import K_L4_IDS
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.testing.pg_guard import database_name
from fastapi.testclient import TestClient

from ailos_api.backup_restore import (
    assert_production_restore_target,
    restore_target_allowed,
)
from ailos_api.bootstrap import simulate_process_restart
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
TRIAL_L4 = "ALG-QUAD-L4-vieta"
_JSON_BLOCK = re.compile(r"\{[\s\S]*\}\n", re.M)


def _dsn() -> str | None:
    return os.environ.get("AILOS_DATABASE_URL", "").strip() or None


def _reset_loop_client() -> TestClient:
    reset_event_store()
    reset_emotion_service()
    reset_school_runtime()
    reset_mistake_runtime()
    reset_content_engine()
    reset_twin_runtime()
    return TestClient(create_app())


def _create_goal(client: TestClient, *, domain_ids: list[str] | None = None) -> dict:
    body: dict = {
        "command_type": "CreateAndActivateGoal",
        "student_id": STUDENT_A,
    }
    if domain_ids is not None:
        body["domain_ids"] = domain_ids
    res = client.post("/commands", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def _parse_cli_json(stdout: str) -> dict:
    match = _JSON_BLOCK.search(stdout)
    assert match, stdout[:500]
    return json.loads(match.group(0))


def _run_publish_cli(*, dsn: str) -> tuple[int, dict, str]:
    env = dict(os.environ)
    env["AILOS_DATABASE_URL"] = dsn
    env["PYTHONPATH"] = str(REPO / "packages" / "domain" / "src") + os.pathsep + env.get(
        "PYTHONPATH", ""
    )
    proc = subprocess.run(
        [sys.executable, "-m", "ailos_domain.content.publish_p1_pack"],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    payload = _parse_cli_json(proc.stdout or "")
    return proc.returncode, payload, out


def test_backup_sh_sets_umask_077() -> None:
    text = (OPS / "backup.sh").read_text(encoding="utf-8")
    assert "umask 077" in text


def test_production_restore_requires_expected_database_match() -> None:
    prod = "postgresql://ailos:x@127.0.0.1:5432/ailos"
    assert restore_target_allowed(prod, allow_production=True) is True
    assert restore_target_allowed(prod, allow_production=False) is False
    with pytest.raises(ValueError, match="expected-database"):
        assert_production_restore_target(prod, expected_database="")
    with pytest.raises(ValueError, match="postgres"):
        assert_production_restore_target(
            "postgresql://ailos:x@127.0.0.1:5432/postgres",
            expected_database="postgres",
        )
    with pytest.raises(ValueError, match="!="):
        assert_production_restore_target(prod, expected_database="ailos_other")
    assert assert_production_restore_target(prod, expected_database="ailos") == "ailos"
    test = "postgresql://ailos:x@127.0.0.1:5432/ailos_test_abc"
    assert restore_target_allowed(test, allow_production=False) is True


def test_production_restore_mismatch_does_not_call_migrations(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Wrong expected DB must fail-closed before apply_migrations."""
    from ailos_api.backup_restore import restore

    calls: list[str] = []

    def _boom_migrate(dsn: str) -> None:  # noqa: ARG001
        calls.append("migrate")
        raise AssertionError("apply_migrations must not run on mismatch")

    monkeypatch.setattr("ailos_api.db.apply_migrations", _boom_migrate)
    archive = tmp_path / "bak"
    archive.mkdir()
    (archive / "MANIFEST.json").write_text(
        json.dumps(
            {
                "tables": [],
                "created_at": "t",
                "git_commit": "x",
                "source_database": "ailos",
                "upload_files": 0,
            }
        ),
        encoding="utf-8",
    )
    (archive / "SHA256SUMS").write_text("", encoding="utf-8")
    monkeypatch.setattr(
        "ailos_api.backup_restore.verify_sha256sums", lambda _a: None
    )
    with pytest.raises(ValueError, match="!="):
        restore(
            archive,
            "postgresql://ailos:x@127.0.0.1:5432/ailos",
            upload_dir=tmp_path / "uploads",
            allow_production=True,
            expected_database="ailos_other",
        )
    assert calls == []


def test_submit_event_causal_order_evidence_mastery_constraint_plan() -> None:
    """EvidenceCreated < MasteryUpdated < Constraint < PlanAdapted? < NextActionIssued."""
    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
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
    types = client.get("/queries/trial-loop").json()["event_types"]
    ev_i = max(i for i, t in enumerate(types) if t == "EvidenceCreated")
    mu_i = max(i for i, t in enumerate(types) if t == "MasteryUpdated")
    assert ev_i < mu_i
    cr_i = min(i for i, t in enumerate(types) if t == "ConstraintRecalculated" and i > mu_i)
    assert mu_i < cr_i
    adapted_after = [i for i, t in enumerate(types) if t == "PlanAdapted" and i > cr_i]
    na_i = min(i for i, t in enumerate(types) if t == "NextActionIssued" and i > cr_i)
    if adapted_after:
        assert adapted_after[0] > cr_i
        assert adapted_after[0] < na_i
        assert str(feedback["adaptation_audit"]).startswith("plan_adapted")
    else:
        assert cr_i < na_i
        assert str(feedback["adaptation_audit"]).startswith("no_adaptation")
    from ailos_api.event_store import get_event_store

    for event in get_event_store().list_all():
        if event.event_type == "MasteryUpdated":
            assert "feedback" not in event.payload
            assert "mistake_id" not in event.payload
            assert "next_action" not in event.payload
            assert "adaptation_audit" not in event.payload
        if event.event_type == "NextActionIssued":
            p = event.payload
            assert "evidence_id" in p and "assessment_id" in p
            assert "plan_adapted" in p and "adaptation_audit" in p
            assert "next_action" in p
            assert "answer" not in p and "explanation" not in p
            assert "mastery_state" not in p
            assert p["adaptation_audit"] == feedback["adaptation_audit"]
            assert p["next_action"] == feedback["next_action"]


def _submit_wrong(client: TestClient) -> dict:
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
    return submit.json()["payload"]


def _assert_feedback_submit_query_restart(client: TestClient, feedback: dict) -> None:
    immediate = client.get("/queries/trial-loop").json()["last_feedback"]
    assert immediate == feedback
    simulate_process_restart()
    restarted = client.get("/queries/trial-loop").json()["last_feedback"]
    assert restarted == feedback
    assert restarted == immediate


def test_feedback_parity_buffers_ok_no_adaptation() -> None:
    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
    feedback = _submit_wrong(client)
    assert feedback["adaptation_audit"] == "no_adaptation:buffers_ok_drum_unchanged"
    assert feedback["plan_adapted"] is False
    _assert_feedback_submit_query_restart(client, feedback)


def test_feedback_parity_plan_blocked_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ailos_domain.planning.errors import PlanValidationError
    from ailos_domain.planning.service import PlanService

    original = PlanService.generate_plan

    def _wrapped(self, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        if kwargs.get("adapt_from") is not None:
            raise PlanValidationError("forced for tp44 — must not leak into audit")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(
        "ailos_api.learning_loop_runtime.requires_replanning", lambda _b: True
    )
    monkeypatch.setattr(PlanService, "generate_plan", _wrapped)
    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
    feedback = _submit_wrong(client)
    assert feedback["adaptation_audit"] == "no_adaptation:plan_blocked:PlanValidationError"
    assert feedback["plan_adapted"] is False
    assert "forced" not in feedback["adaptation_audit"]
    from ailos_api.event_store import get_event_store

    issued = [
        e for e in get_event_store().list_all() if e.event_type == "NextActionIssued"
    ]
    assert issued
    assert (
        issued[-1].payload["adaptation_audit"]
        == "no_adaptation:plan_blocked:PlanValidationError"
    )
    _assert_feedback_submit_query_restart(client, feedback)


def test_feedback_parity_plan_adapted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ailos_api.learning_loop_runtime.requires_replanning", lambda _b: True
    )
    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
    feedback = _submit_wrong(client)
    assert feedback["adaptation_audit"] == "plan_adapted"
    assert feedback["plan_adapted"] is True
    types = client.get("/queries/trial-loop").json()["event_types"]
    assert "PlanAdapted" in types
    assert "NextActionIssued" in types
    _assert_feedback_submit_query_restart(client, feedback)


def test_no_startup_auto_publish_of_alg_chain() -> None:
    """Startup paths must not call TP-42 chain publish (QUAD owner bank is separate)."""
    paths = [
        REPO / "apps" / "api" / "src" / "ailos_api" / "bootstrap.py",
        REPO / "apps" / "api" / "src" / "ailos_api" / "http_app.py",
        REPO / "apps" / "api" / "src" / "ailos_api" / "content_runtime.py",
    ]
    banned = ("publish_alg_chain_draft_bank", "publish_p1_alg_chain_pack")
    hits: list[str] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for token in banned:
            if token in text:
                hits.append(f"{path.name}:{token}")
    assert hits == []


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_cli_publish_process_idempotent_via_main() -> None:
    """Real CLI twice in separate processes — coverage from PG hydrate, not empty store."""
    from ailos_api.backup_restore import create_restore_database, drop_restore_database
    from ailos_api.db import apply_migrations

    admin = os.environ.get("AILOS_DATABASE_URL_DEV", "").strip() or _dsn()
    assert admin
    name, dsn = create_restore_database(admin)
    assert name.startswith("ailos_test_")
    try:
        apply_migrations(dsn)
        code1, payload1, raw1 = _run_publish_cli(dsn=dsn)
        assert code1 == 0, raw1[-2000:]
        stats1 = payload1["publish_stats"]
        assert stats1["published"] == 396
        assert payload1["coverage"]["k"] == 33
        assert payload1["coverage"]["unique_fingerprints"] == 396
        assert payload1["coverage"]["all_meet_min"] is True
        assert payload1["selector"]["ok"] is True

        code2, payload2, raw2 = _run_publish_cli(dsn=dsn)
        assert code2 == 0, raw2[-2000:]
        stats2 = payload2["publish_stats"]
        assert stats2["published"] == 0
        assert stats2["skipped_existing"] == 396
        assert payload2["coverage"]["k"] == 33
        assert payload2["coverage"]["unique_fingerprints"] == 396
        assert payload2["coverage"]["all_meet_min"] is True
        assert payload2["selector"]["ok"] is True
        assert len(K_L4_IDS) == 33
    finally:
        drop_restore_database(admin, name)


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_published_explanation_survives_hydrate_and_is_not_leaked() -> None:
    from ailos_domain.content.models import ContentItemStore

    from ailos_api.backup_restore import create_restore_database, drop_restore_database
    from ailos_api.content_persist import hydrate_published_into_store
    from ailos_api.db import apply_migrations

    admin = os.environ.get("AILOS_DATABASE_URL_DEV", "").strip() or _dsn()
    assert admin
    name, dsn = create_restore_database(admin)
    prev = os.environ.get("AILOS_DATABASE_URL")
    try:
        apply_migrations(dsn)
        code, payload, raw = _run_publish_cli(dsn=dsn)
        assert code == 0, raw[-1000:]
        assert payload["publish_stats"]["published"] == 396
        os.environ["AILOS_DATABASE_URL"] = dsn
        store = ContentItemStore()
        added = hydrate_published_into_store(store)
        assert added == 396
        explained = 0
        for q in store.questions_published():
            item = store.require(q.content_item_id)
            if item.l4_id not in K_L4_IDS:
                continue
            assert item.parsed is not None
            assert item.parsed.answer or (item.parsed.spec or {}).get("answer")
            assert item.parsed.explanation, f"missing explanation for {item.l4_id}"
            explained += 1
        assert explained == 396
    finally:
        if prev is None:
            os.environ.pop("AILOS_DATABASE_URL", None)
        else:
            os.environ["AILOS_DATABASE_URL"] = prev
        drop_restore_database(admin, name)

    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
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
    blob = json.dumps(attempt, ensure_ascii=False)
    assert "answer" not in attempt
    assert "answer_key" not in attempt
    assert "explanation" not in attempt
    assert "解析" not in blob


def test_restart_before_submit_keeps_attempt_and_allows_submit() -> None:
    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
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
    assert attempt["stem"]
    assert attempt.get("attempt_id")
    before = client.get("/queries/trial-loop").json()["current_attempt"]
    assert before == attempt
    simulate_process_restart()
    after = client.get("/queries/trial-loop").json()["current_attempt"]
    assert after is not None
    assert after == before
    assert after["stem"] == attempt["stem"]
    assert after["options"] == attempt["options"]
    assert after["attempt_id"] == attempt["attempt_id"]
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
    assert submit.json()["payload"]["evidence_status"] == "committed"


def test_restart_after_submit_full_feedback_parity_and_idempotent() -> None:
    client = _reset_loop_client()
    _create_goal(client, domain_ids=[TRIAL_L4])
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
    assert feedback["next_action"] is not None
    assert feedback["adaptation_audit"]
    snapshot = {
        "goal": client.get("/queries/trial-loop").json()["active_goal"],
        "attempt": client.get("/queries/today-view", params={"student_id": STUDENT_A}).json()[
            "current_attempt"
        ],
        "feedback": client.get("/queries/trial-loop").json()["last_feedback"],
        "mastery": client.get("/queries/trial-loop").json()["mastery_states"],
        "plan": client.get("/queries/trial-loop").json()["plan"],
        "mistakes": client.get(
            "/queries/mistake-book", params={"student_id": STUDENT_A}
        ).json()["mistakes"],
        "evidence_count": client.get("/queries/trial-loop")
        .json()["event_types"]
        .count("EvidenceCreated"),
    }
    assert snapshot["attempt"] is None
    assert snapshot["feedback"] == feedback
    simulate_process_restart()
    restarted = {
        "goal": client.get("/queries/trial-loop").json()["active_goal"],
        "attempt": client.get("/queries/today-view", params={"student_id": STUDENT_A}).json()[
            "current_attempt"
        ],
        "feedback": client.get("/queries/trial-loop").json()["last_feedback"],
        "mastery": client.get("/queries/trial-loop").json()["mastery_states"],
        "plan": client.get("/queries/trial-loop").json()["plan"],
        "mistakes": client.get(
            "/queries/mistake-book", params={"student_id": STUDENT_A}
        ).json()["mistakes"],
        "evidence_count": client.get("/queries/trial-loop")
        .json()["event_types"]
        .count("EvidenceCreated"),
    }
    assert restarted["goal"] == snapshot["goal"]
    assert restarted["attempt"] is None
    assert restarted["feedback"] == snapshot["feedback"]
    assert restarted["feedback"]["mistake_id"] == feedback["mistake_id"]
    assert restarted["feedback"]["mistake_state"] == feedback["mistake_state"]
    assert restarted["feedback"]["next_action"] == feedback["next_action"]
    assert restarted["feedback"]["adaptation_audit"] == feedback["adaptation_audit"]
    assert [m["p_know"] for m in restarted["mastery"]] == [
        m["p_know"] for m in snapshot["mastery"]
    ]
    assert restarted["plan"]["plan_id"] == snapshot["plan"]["plan_id"]
    assert restarted["evidence_count"] == snapshot["evidence_count"]
    found = next(m for m in restarted["mistakes"] if m["id"] == feedback["mistake_id"])
    assert found["state"] != "Resolved"
    again = client.post(
        "/commands",
        json={
            "command_type": "SubmitNextActionAnswer",
            "student_id": STUDENT_A,
            "assessment_id": attempt["assessment_id"],
            "item_id": attempt["item_id"],
            "response": "B",
        },
    )
    assert again.status_code == 200
    assert again.json()["payload"]["idempotent"] is True
    assert (
        client.get("/queries/trial-loop").json()["event_types"].count("EvidenceCreated")
        == snapshot["evidence_count"]
    )


def test_goal_domain_ids_drive_selection_not_hardcoded_quad() -> None:
    client = _reset_loop_client()
    other = "ALG-QUAD-L4-disc"
    created = _create_goal(client, domain_ids=[other])
    assert other in created["payload"]["domain_ids"]
    start = client.post(
        "/commands",
        json={
            "command_type": "StartNextAction",
            "student_id": STUDENT_A,
            "plan_item_id": None,
        },
    )
    assert start.status_code == 200, start.text
    kps = start.json()["payload"]["current_attempt"]["knowledge_point_ids"]
    assert other in kps
    assert TRIAL_L4 not in kps or other == TRIAL_L4


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_restore_database_serves_matching_key_queries(tmp_path: Path) -> None:
    """Restore into ailos_test_* then boot API against it and compare Query fields."""
    from uuid import uuid4

    from ailos_domain.events import EventEnvelope, PostgresEventStore

    from ailos_api.backup_restore import (
        backup,
        create_restore_database,
        drop_restore_database,
        restore,
    )
    from ailos_api.bootstrap import bootstrap_on_startup, reset_runtimes_for_rebuild

    dsn = _dsn()
    assert dsn is not None
    assert database_name(dsn).startswith("ailos_test_")
    uploads = tmp_path / "uploads"
    uploads.mkdir(exist_ok=True)
    event_id = uuid4()
    mistake_id = uuid4()
    store = PostgresEventStore(dsn)
    try:
        store.append(
            EventEnvelope.create(
                event_type="MistakeCreated",
                student_id=STUDENT_A_ID,
                producer_context="tp44-restore-query",
                payload={
                    "mistake_id": str(mistake_id),
                    "to_state": "Detected",
                    "source_attempt_id": str(event_id),
                },
                event_id=event_id,
            )
        )
    finally:
        store.close()
    import psycopg

    with psycopg.connect(dsn) as conn:
        conn.execute(
            """
            INSERT INTO mistake (
                id, student_id, image_ref, state, last_event_id, kp_ids
            ) VALUES (%s, %s, %s, 'Detected', %s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            (
                mistake_id,
                STUDENT_A_ID,
                "img-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                event_id,
                ["ALG-QUAD-L4-vieta"],
            ),
        )
        conn.commit()

    archive = backup(dsn, upload_dir=uploads, out_root=tmp_path / "backups")
    admin = os.environ.get("AILOS_DATABASE_URL_DEV", "").strip() or dsn
    restore_name = ""
    prev_url = os.environ.get("AILOS_DATABASE_URL")
    prev_store = os.environ.get("AILOS_EVENT_STORE")
    try:
        restore_name, restore_dsn = create_restore_database(admin)
        assert restore_name.startswith("ailos_test_")
        restore(archive, restore_dsn, upload_dir=tmp_path / "restore-uploads")
        os.environ["AILOS_DATABASE_URL"] = restore_dsn
        os.environ["AILOS_EVENT_STORE"] = "postgres"
        reset_event_store()
        reset_runtimes_for_rebuild()
        bootstrap_on_startup(dsn=restore_dsn)
        client = TestClient(create_app())
        book = client.get(
            "/queries/mistake-book", params={"student_id": STUDENT_A}
        ).json()
        found = next(m for m in book["mistakes"] if m["id"] == str(mistake_id))
        assert found["state"] == "Detected"
        assert found["student_id"] == STUDENT_A
        loop = client.get("/queries/trial-loop").json()
        assert "MistakeCreated" in loop["event_types"]
    finally:
        if prev_url is None:
            os.environ.pop("AILOS_DATABASE_URL", None)
        else:
            os.environ["AILOS_DATABASE_URL"] = prev_url
        if prev_store is None:
            os.environ.pop("AILOS_EVENT_STORE", None)
        else:
            os.environ["AILOS_EVENT_STORE"] = prev_store
        reset_event_store()
        reset_content_engine()
        if restore_name:
            drop_restore_database(admin, restore_name)


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
@pytest.mark.skipif(os.name == "nt", reason="POSIX file mode bits")
def test_backup_files_not_world_readable(tmp_path: Path) -> None:
    from ailos_api.backup_restore import backup

    dsn = _dsn()
    assert dsn is not None
    uploads = tmp_path / "uploads"
    uploads.mkdir(exist_ok=True)
    archive = backup(dsn, upload_dir=uploads, out_root=tmp_path / "backups")
    mode = stat.S_IMODE(archive.stat().st_mode)
    assert mode & 0o077 == 0
    for path in archive.rglob("*"):
        if path.is_file():
            fmode = stat.S_IMODE(path.stat().st_mode)
            assert fmode & 0o077 == 0, path
