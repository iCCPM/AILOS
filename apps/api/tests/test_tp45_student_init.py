"""TP-45: explicit Student A init; no production auto-seed; fail-closed startup."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.testing.pg_guard import database_name

from ailos_api.bootstrap import (
    StudentProfileMissingError,
    bootstrap_on_startup,
    hydrate_settings_from_db,
)

REPO = Path(__file__).resolve().parents[3]
API_SRC = REPO / "apps" / "api" / "src"
OPS = REPO / "ops"


def _dsn() -> str | None:
    return os.environ.get("AILOS_DATABASE_URL", "").strip() or None


def _parse_cli_json(stdout: str) -> dict:
    start = stdout.find("{")
    end = stdout.rfind("}")
    assert start != -1 and end != -1, stdout[:500]
    return json.loads(stdout[start : end + 1])


def _profile_count(dsn: str) -> int:
    import psycopg

    with psycopg.connect(dsn) as conn:
        row = conn.execute("SELECT count(*) FROM student_profile").fetchone()
    return int(row[0] if row else 0)


def _run_init_cli(*, dsn: str) -> tuple[int, dict, str]:
    env = dict(os.environ)
    env["AILOS_DATABASE_URL"] = dsn
    proc = subprocess.run(
        [sys.executable, "-m", "ailos_api.init_p1_student"],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    payload = _parse_cli_json(proc.stdout or "")
    return proc.returncode, payload, out


def test_startup_sources_do_not_auto_seed_student_a() -> None:
    """Production startup must not persist or default-inject student_a_profile."""
    bootstrap = (API_SRC / "ailos_api" / "bootstrap.py").read_text(encoding="utf-8")
    settings = (API_SRC / "ailos_api" / "settings_runtime.py").read_text(encoding="utf-8")
    http_app = (API_SRC / "ailos_api" / "http_app.py").read_text(encoding="utf-8")
    assert "student_a_profile" not in bootstrap
    assert "persist_student_profile" not in bootstrap
    assert "from ailos_api.init_p1_student" not in bootstrap
    assert "init_p1_student_a" not in bootstrap
    assert "from ailos_api.init_p1_student" not in http_app
    assert "init_p1_student_a" not in http_app
    assert "student_a_profile()" not in settings
    assert "setdefault(STUDENT_A_ID" not in settings
    assert "http://127.0.0.1:5173" in bootstrap
    assert "http://127.0.0.1:5174" in bootstrap


def test_ops_readme_points_at_tp45_and_expected_database() -> None:
    text = (OPS / "README.md").read_text(encoding="utf-8")
    assert "grep=^TP-45:" in text
    assert "python -m ailos_api.init_p1_student" in text
    assert "--expected-database" in text
    assert "--i-understand-production" in text


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_hydrate_fail_closed_without_student_profile_does_not_write() -> None:
    from ailos_api.backup_restore import create_restore_database, drop_restore_database
    from ailos_api.db import apply_migrations
    from ailos_api.settings_runtime import reset_settings_runtime

    admin = os.environ.get("AILOS_DATABASE_URL_DEV", "").strip() or _dsn()
    assert admin
    name, empty_dsn = create_restore_database(admin)
    assert name.startswith("ailos_test_")
    prev = os.environ.get("AILOS_DATABASE_URL")
    try:
        apply_migrations(empty_dsn)
        assert _profile_count(empty_dsn) == 0
        os.environ["AILOS_DATABASE_URL"] = empty_dsn
        reset_settings_runtime()
        with pytest.raises(StudentProfileMissingError, match="init_p1_student"):
            hydrate_settings_from_db()
        assert _profile_count(empty_dsn) == 0
        with pytest.raises(StudentProfileMissingError, match="init_p1_student"):
            bootstrap_on_startup(dsn=empty_dsn)
        assert _profile_count(empty_dsn) == 0
    finally:
        if prev is None:
            os.environ.pop("AILOS_DATABASE_URL", None)
        else:
            os.environ["AILOS_DATABASE_URL"] = prev
        reset_settings_runtime()
        drop_restore_database(admin, name)


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_init_cli_is_idempotent_and_does_not_clobber() -> None:
    import psycopg

    from ailos_api.backup_restore import create_restore_database, drop_restore_database
    from ailos_api.db import apply_migrations

    admin = os.environ.get("AILOS_DATABASE_URL_DEV", "").strip() or _dsn()
    assert admin
    name, dsn = create_restore_database(admin)
    assert database_name(dsn).startswith("ailos_test_")
    try:
        apply_migrations(dsn)
        code1, payload1, raw1 = _run_init_cli(dsn=dsn)
        assert code1 == 0, raw1[-2000:]
        assert payload1["ok"] is True
        assert payload1["written"] == 1
        assert payload1["skipped_existing"] == 0
        assert payload1["student_id"] == str(STUDENT_A_ID)
        assert payload1["student_profile"]["target_exam"] == "shenzhen_zhongkao"
        assert _profile_count(dsn) == 1

        code2, payload2, raw2 = _run_init_cli(dsn=dsn)
        assert code2 == 0, raw2[-2000:]
        assert payload2["written"] == 0
        assert payload2["skipped_existing"] == 1
        assert _profile_count(dsn) == 1

        with psycopg.connect(dsn) as conn:
            conn.execute(
                """
                UPDATE student_profile
                SET target_exam = 'guangdong_gaokao'
                WHERE student_id = %s::uuid
                """,
                (str(STUDENT_A_ID),),
            )
            conn.commit()
        code3, payload3, raw3 = _run_init_cli(dsn=dsn)
        assert code3 == 0, raw3[-2000:]
        assert payload3["written"] == 0
        assert payload3["skipped_existing"] == 1
        assert payload3["student_profile"]["target_exam"] == "guangdong_gaokao"
        with psycopg.connect(dsn) as conn:
            row = conn.execute(
                "SELECT target_exam FROM student_profile WHERE student_id = %s::uuid",
                (str(STUDENT_A_ID),),
            ).fetchone()
        assert row is not None
        assert row[0] == "guangdong_gaokao"
    finally:
        drop_restore_database(admin, name)
