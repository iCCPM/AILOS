"""TP-43 Postgres + upload backup/restore (no new runtime dependencies).

Destructive restore targets must be ``ailos_test_*`` unless the operator
passes ``--i-understand-production``. Daily backups write a UTC timestamp
directory plus SHA256SUMS. Secrets never belong in the archive manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from ailos_domain.testing.pg_guard import (
    TEST_DB_PREFIX,
    assert_dsn_is_test_database,
    assert_test_database_name,
    current_database,
    database_name,
    guarded_create_database,
    guarded_drop_database,
    replace_database_name,
)

SKIP_TABLES = frozenset({"schema_migrations"})
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESTORE_ORDER = (
    "api_key_store",
    "model_profile",
    "learning_event",
    "knowledge_point",
    "knowledge_edge",
    "skill",
    "knowledge_point_skill",
    "content_item",
    "question",
    "site_source",
    "crawl_idle_window",
    "crawl_policy",
    "crawl_fetch_log",
    "mastery_state",
    "mastery_snapshot",
    "mastery_competency",
    "evidence",
    "mistake",
    "twin_state",
    "emotion_state",
    "student_profile",
    "learning_goal",
    "learning_objective",
    "school_calendar",
    "semester",
    "class_schedule",
    "teaching_progress",
    "exam_schedule",
    "homework_item",
    "model_route",
    "planning_policy",
)


def utc_stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def ident(name: str) -> str:
    if not _IDENT_RE.fullmatch(name):
        raise ValueError(f"unsafe SQL identifier: {name!r}")
    return f'"{name}"'


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def postgres_status(dsn: str | None) -> str:
    """ok / error / unset — never include the DSN in the return value."""
    if not dsn:
        return "unset"
    try:
        import psycopg

        with psycopg.connect(dsn, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return "ok"
    except Exception:
        return "error"


def git_commit(repo: Path | None = None) -> str:
    env = os.environ.get("AILOS_GIT_COMMIT", "").strip()
    if env:
        return env
    root = repo or Path(__file__).resolve().parents[4]
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


def list_user_tables(conn: object) -> list[str]:
    rows = conn.execute(  # type: ignore[attr-defined]
        """
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
        """
    ).fetchall()
    names: list[str] = []
    for row in rows:
        name = str(row[0])
        if name not in SKIP_TABLES:
            names.append(name)
    return names


def ordered_tables(names: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for name in RESTORE_ORDER:
        if name in names:
            ordered.append(name)
            seen.add(name)
    for name in names:
        if name not in seen:
            ordered.append(name)
    return ordered


def _copy_out(conn: object, table: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with conn.cursor() as cur:  # type: ignore[attr-defined]
        with dest.open("wb") as handle:
            with cur.copy(f"COPY {ident(table)} TO STDOUT") as copy:
                while data := copy.read():
                    handle.write(data)


def _copy_in(conn: object, table: str, src: Path) -> None:
    payload = src.read_bytes()
    with conn.cursor() as cur:  # type: ignore[attr-defined]
        with cur.copy(f"COPY {ident(table)} FROM STDIN") as copy:
            if payload:
                copy.write(payload)


def write_sha256sums(root: Path) -> Path:
    lines: list[str] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if path.name == "SHA256SUMS":
            continue
        rel = path.relative_to(root).as_posix()
        lines.append(f"{sha256_file(path)}  {rel}")
    out = root / "SHA256SUMS"
    out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return out


def verify_sha256sums(root: Path) -> None:
    sums = root / "SHA256SUMS"
    if not sums.is_file():
        raise FileNotFoundError("SHA256SUMS missing")
    for line in sums.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        path = root / rel
        if sha256_file(path) != digest:
            raise ValueError(f"checksum mismatch: {rel}")


def restrict_backup_mode(root: Path) -> None:
    """Owner-only files (contains api_key_store). No-op on Windows ACLs."""
    if os.name == "nt":
        return
    os.chmod(root, 0o700)
    for path in root.rglob("*"):
        os.chmod(path, 0o700 if path.is_dir() else 0o600)


def restore_target_allowed(dsn: str, *, allow_production: bool) -> bool:
    """True when restore may run against *dsn* (test DB unless production)."""
    name = database_name(dsn)
    if allow_production:
        return bool(name)
    try:
        assert_test_database_name(name, action="restore")
        return True
    except Exception:
        return False


def assert_production_restore_target(
    target_dsn: str,
    *,
    expected_database: str,
    conn: object | None = None,
) -> str:
    """Fail-closed production restore: DSN name + live current_database must match.

    Requires an explicit expected database name that is neither empty nor the
    default ``postgres`` maintenance database.
    """
    expected = (expected_database or "").strip()
    if not expected:
        raise ValueError(
            "production restore requires --expected-database matching current_database()"
        )
    if expected == "postgres":
        raise ValueError("production restore refuses default database name 'postgres'")
    dsn_name = database_name(target_dsn)
    if not dsn_name:
        raise ValueError("production restore target DSN missing database name")
    if dsn_name != expected:
        raise ValueError(
            f"production restore DSN database {dsn_name!r} != expected {expected!r}"
        )
    if conn is not None:
        live = current_database(conn)
        if live != expected:
            raise ValueError(
                f"production restore current_database()={live!r} != expected {expected!r}"
            )
    return expected


def backup(
    dsn: str,
    *,
    upload_dir: Path,
    out_root: Path,
    git_sha: str | None = None,
) -> Path:
    """Write timestamped backup of all public tables + upload files."""
    import psycopg

    stamp = utc_stamp()
    dest = out_root / f"ailos-{stamp}"
    dest.mkdir(parents=True, exist_ok=False)
    tables_dir = dest / "tables"
    tables_dir.mkdir()
    with psycopg.connect(dsn) as conn:
        db_name = current_database(conn)
        tables = ordered_tables(list_user_tables(conn))
        for table in tables:
            _copy_out(conn, table, tables_dir / f"{table}.copy")
    uploads_src = Path(upload_dir)
    uploads_dst = dest / "uploads"
    if uploads_src.is_dir():
        shutil.copytree(uploads_src, uploads_dst, dirs_exist_ok=True)
    else:
        uploads_dst.mkdir()
    upload_files = [p for p in uploads_dst.rglob("*") if p.is_file()]
    manifest = {
        "created_at": stamp,
        "git_commit": git_sha or git_commit(),
        "source_database": db_name,
        "tables": tables,
        "upload_files": len(upload_files),
    }
    (dest / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_sha256sums(dest)
    restrict_backup_mode(dest)
    return dest


def _truncate_user_tables(conn: object, *, allow_production: bool = False) -> None:
    name = current_database(conn)
    if not allow_production:
        assert_test_database_name(name, action="TRUNCATE CASCADE")
    tables = list_user_tables(conn)
    if not tables:
        return
    quoted = ", ".join(ident(t) for t in tables)
    conn.execute(f"TRUNCATE {quoted} CASCADE")  # type: ignore[attr-defined]


def restore(
    archive: Path,
    target_dsn: str,
    *,
    upload_dir: Path,
    allow_production: bool = False,
    expected_database: str | None = None,
) -> dict[str, Any]:
    """Restore into *target_dsn*. Default: only ``ailos_test_*``.

    Production override requires both ``allow_production=True`` and an
    ``expected_database`` that exactly matches DSN name and
    ``SELECT current_database()`` — verified on a live connection *before*
    ``apply_migrations`` / truncate.
    """
    import psycopg

    from ailos_api.db import apply_migrations

    if not allow_production:
        assert_dsn_is_test_database(target_dsn, action="restore")
    else:
        expected = str(expected_database or "")
        # DSN name must match before any connection / migration work.
        assert_production_restore_target(target_dsn, expected_database=expected)
        with psycopg.connect(target_dsn) as conn:
            assert_production_restore_target(
                target_dsn, expected_database=expected, conn=conn
            )
    verify_sha256sums(archive)
    manifest = json.loads((archive / "MANIFEST.json").read_text(encoding="utf-8"))
    apply_migrations(target_dsn)
    tables_dir = archive / "tables"
    with psycopg.connect(target_dsn) as conn:
        if allow_production:
            assert_production_restore_target(
                target_dsn,
                expected_database=str(expected_database or ""),
                conn=conn,
            )
        _truncate_user_tables(conn, allow_production=allow_production)
        present = set(list_user_tables(conn))
        for table in ordered_tables(list(manifest["tables"])):
            src = tables_dir / f"{table}.copy"
            if table not in present or not src.is_file():
                continue
            _copy_in(conn, table, src)
        conn.commit()
        counts = _row_counts(conn)
    uploads_src = archive / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    if uploads_src.is_dir():
        for path in uploads_src.rglob("*"):
            if path.is_file():
                dest = upload_dir / path.relative_to(uploads_src)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dest)
    return {"manifest": manifest, "counts": counts, "database": database_name(target_dsn)}


def _row_counts(conn: object) -> dict[str, int]:
    out: dict[str, int] = {}
    for table in list_user_tables(conn):
        row = conn.execute(f"SELECT count(*) FROM {ident(table)}").fetchone()  # type: ignore[attr-defined]
        out[table] = int(row[0]) if row else 0
    return out


def snapshot_for_reconcile(dsn: str, upload_dir: Path) -> dict[str, Any]:
    import psycopg

    with psycopg.connect(dsn) as conn:
        event_ids = [
            str(r[0])
            for r in conn.execute(
                "SELECT event_id FROM learning_event ORDER BY occurred_at, event_id"
            ).fetchall()
        ]
        evidence_ids = [
            str(r[0])
            for r in conn.execute(
                "SELECT evidence_id FROM evidence ORDER BY created_at, evidence_id"
            ).fetchall()
        ]
        mistake_ids = [
            str(r[0]) for r in conn.execute("SELECT id FROM mistake ORDER BY id").fetchall()
        ]
        counts = _row_counts(conn)
    uploads = {
        p.relative_to(upload_dir).as_posix(): sha256_file(p)
        for p in sorted(Path(upload_dir).rglob("*"))
        if p.is_file()
    }
    return {
        "event_ids": event_ids,
        "evidence_ids": evidence_ids,
        "mistake_ids": mistake_ids,
        "counts": counts,
        "uploads": uploads,
    }


def reconcile(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    keys = ("event_ids", "evidence_ids", "mistake_ids", "uploads")
    mismatches = {
        key: {"left": left.get(key), "right": right.get(key)}
        for key in keys
        if left.get(key) != right.get(key)
    }
    count_diff = {
        table: (left["counts"].get(table, 0), right["counts"].get(table, 0))
        for table in sorted(set(left["counts"]) | set(right["counts"]))
        if left["counts"].get(table, 0) != right["counts"].get(table, 0)
    }
    if count_diff:
        mismatches["counts"] = count_diff
    return {"ok": not mismatches, "mismatches": mismatches}


def create_restore_database(admin_dsn: str) -> tuple[str, str]:
    """Create an independent ``ailos_test_restore_*`` database."""
    import psycopg

    name = f"{TEST_DB_PREFIX}restore_{uuid4().hex[:10]}"
    assert_test_database_name(name, action="CREATE DATABASE")
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        guarded_create_database(conn, name)
    return name, replace_database_name(admin_dsn, name)


def drop_restore_database(admin_dsn: str, db_name: str) -> None:
    import psycopg

    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        conn.execute(
            """
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = %s AND pid <> pg_backend_pid()
            """,
            (db_name,),
        )
        guarded_drop_database(conn, db_name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AILOS TP-43 backup/restore")
    sub = parser.add_subparsers(dest="cmd", required=True)
    ping = sub.add_parser("ping-db")
    ping.add_argument("--dsn", default=os.environ.get("AILOS_DATABASE_URL", ""))
    bak = sub.add_parser("backup")
    bak.add_argument("--dsn", default=os.environ.get("AILOS_DATABASE_URL", ""))
    bak.add_argument("--upload-dir", default=os.environ.get("AILOS_UPLOAD_DIR", ".uploads"))
    bak.add_argument("--out", required=True)
    rst = sub.add_parser("restore")
    rst.add_argument("--archive", required=True)
    rst.add_argument("--dsn", default=os.environ.get("AILOS_DATABASE_URL", ""))
    rst.add_argument("--upload-dir", default=os.environ.get("AILOS_UPLOAD_DIR", ".uploads"))
    rst.add_argument("--i-understand-production", action="store_true")
    rst.add_argument(
        "--expected-database",
        default="",
        help="Required with --i-understand-production; must match current_database().",
    )
    args = parser.parse_args(argv)
    if args.cmd == "ping-db":
        status = postgres_status(args.dsn.strip() or None)
        print(status)
        return 0 if status == "ok" else 1
    if args.cmd == "backup":
        dest = backup(
            args.dsn,
            upload_dir=Path(args.upload_dir),
            out_root=Path(args.out),
        )
        print(str(dest))
        return 0
    restore(
        Path(args.archive),
        args.dsn,
        upload_dir=Path(args.upload_dir),
        allow_production=args.i_understand_production,
        expected_database=args.expected_database or None,
    )
    print("restore-ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
