"""AILOS API application package (skeleton)."""

from __future__ import annotations

import os

__version__ = "0.1.0"


def health() -> dict[str, str]:
    """Readiness payload. Postgres status never includes the DSN."""
    from ailos_domain import __version__ as domain_version

    from ailos_api.backup_restore import postgres_status

    dsn = os.environ.get("AILOS_DATABASE_URL", "").strip() or None
    return {
        "status": "ok",
        "api": __version__,
        "domain": domain_version,
        "postgres": postgres_status(dsn),
    }
