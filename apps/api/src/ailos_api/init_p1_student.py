"""TP-45 — explicit, idempotent P1 Student A ``student_profile`` init.

Never imported by API startup / bootstrap / SettingsRuntime construction.
Only this CLI (or tests calling ``init_p1_student_a``) writes the P1 fixture
into ``student_profile``. Startup hydrates existing rows or fail-closes.

Operator::

    python -m ailos_api.init_p1_student
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from ailos_domain.fixtures import ACCOUNT_A_ID, STUDENT_A_ID, student_a_profile
from ailos_domain.student import Student, StudentProfile


def _database_url(dsn: str | None = None) -> str:
    raw = (dsn or os.environ.get("AILOS_DATABASE_URL", "")).strip()
    if not raw:
        raise ValueError("AILOS_DATABASE_URL required for P1 student init")
    return raw


@contextmanager
def _temporary_database_url(dsn: str) -> Iterator[None]:
    prev = os.environ.get("AILOS_DATABASE_URL")
    os.environ["AILOS_DATABASE_URL"] = dsn
    try:
        yield
    finally:
        if prev is None:
            os.environ.pop("AILOS_DATABASE_URL", None)
        else:
            os.environ["AILOS_DATABASE_URL"] = prev


def _profile_public(student_id: UUID, profile: StudentProfile) -> dict[str, Any]:
    return {
        "student_id": str(student_id),
        "enabled_subjects": sorted(profile.enabled_subjects),
        "target_exam": profile.target_exam,
        "stage": profile.stage,
        "content_packs_enabled": sorted(profile.content_packs_enabled),
    }


def init_p1_student_a(*, dsn: str | None = None) -> dict[str, Any]:
    """Persist Student A once. Second call skips an existing row (no clobber)."""
    from ailos_api.db import apply_migrations
    from ailos_api.settings_persist import load_student_profiles, persist_student_profile

    target = _database_url(dsn)
    apply_migrations(target)
    student = Student(
        student_id=STUDENT_A_ID,
        account_id=ACCOUNT_A_ID,
        profile=student_a_profile(),
    )
    payload = student.to_profile_dict()
    with _temporary_database_url(target):
        existing = load_student_profiles()
        if STUDENT_A_ID in existing:
            return {
                "written": 0,
                "skipped_existing": 1,
                "student_id": str(STUDENT_A_ID),
                "student_profile": _profile_public(STUDENT_A_ID, existing[STUDENT_A_ID]),
            }
        persist_student_profile(payload)
    return {
        "written": 1,
        "skipped_existing": 0,
        "student_id": str(STUDENT_A_ID),
        "student_profile": payload,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Explicit TP-45 init of P1 Student A student_profile "
            "(never auto at API startup)."
        )
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres DSN; defaults to AILOS_DATABASE_URL.",
    )
    args = parser.parse_args(argv)
    try:
        result = init_p1_student_a(dsn=args.dsn.strip() or None)
    except Exception as exc:
        print(
            json.dumps(
                {"ok": False, "error": type(exc).__name__, "detail": str(exc)},
                ensure_ascii=False,
            )
        )
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
