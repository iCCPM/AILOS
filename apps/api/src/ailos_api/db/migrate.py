"""Sequential SQL migrations + schema_migrations version table (TP-25; no alembic)."""

from __future__ import annotations

from pathlib import Path

import psycopg

# apps/api/migrations — adjacent to package root when installed editable from apps/api.
_MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "migrations"


def migrations_dir() -> Path:
    """Resolve migrations directory (repo layout: apps/api/migrations)."""
    if _MIGRATIONS_DIR.is_dir():
        return _MIGRATIONS_DIR
    # Fallback: cwd-relative (uvicorn from apps/api).
    alt = Path.cwd() / "migrations"
    if alt.is_dir():
        return alt
    raise FileNotFoundError(
        f"migrations directory not found at {_MIGRATIONS_DIR} or {alt}"
    )


def list_migration_files(directory: Path | None = None) -> list[Path]:
    root = directory or migrations_dir()
    return sorted(p for p in root.glob("*.sql") if p.is_file())


def ensure_schema_migrations(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version text PRIMARY KEY,
            applied_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )


def applied_versions(conn: psycopg.Connection) -> set[str]:
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {r[0] for r in rows}


def apply_migrations(
    dsn: str,
    *,
    directory: Path | None = None,
) -> list[str]:
    """Apply pending ``*.sql`` files in name order. Returns newly applied versions.

    Idempotent: a second run with the same DB applies nothing.
    """
    root = directory or migrations_dir()
    applied_now: list[str] = []
    with psycopg.connect(dsn, autocommit=False) as conn:
        ensure_schema_migrations(conn)
        done = applied_versions(conn)
        for path in list_migration_files(root):
            version = path.stem
            if version in done:
                continue
            sql = path.read_text(encoding="utf-8")
            with conn.transaction():
                conn.execute(sql)
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (version,),
                )
            applied_now.append(version)
            done.add(version)
        conn.commit()
    return applied_now
