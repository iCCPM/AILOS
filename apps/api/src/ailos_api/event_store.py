"""Shared EventStore factory for API runtimes (TP-25).

Env:
  AILOS_DATABASE_URL — Postgres DSN; when set (and store mode allows), use Postgres.
  AILOS_EVENT_STORE — ``memory`` | ``postgres`` | empty(auto).
    auto: postgres if AILOS_DATABASE_URL else memory.
  AILOS_SKIP_MIGRATE — if ``1``, lifespan skips auto-migrate.
"""

from __future__ import annotations

import os

from ailos_domain.events import EventStore, InMemoryEventStore, PostgresEventStore

_STORE: EventStore | None = None
_PG_STORE: PostgresEventStore | None = None


def database_url() -> str | None:
    raw = os.environ.get("AILOS_DATABASE_URL", "").strip()
    return raw or None


def event_store_mode() -> str:
    raw = os.environ.get("AILOS_EVENT_STORE", "").strip().lower()
    if raw in {"memory", "postgres"}:
        return raw
    return "postgres" if database_url() else "memory"


def get_event_store() -> EventStore:
    """Process-wide shared store (all runtimes append to one log when Postgres)."""
    global _STORE, _PG_STORE
    if _STORE is not None:
        return _STORE
    mode = event_store_mode()
    if mode == "postgres":
        dsn = database_url()
        if not dsn:
            raise RuntimeError(
                "AILOS_EVENT_STORE=postgres requires AILOS_DATABASE_URL"
            )
        _PG_STORE = PostgresEventStore(dsn)
        _STORE = _PG_STORE
        return _STORE
    _STORE = InMemoryEventStore()
    return _STORE


def reset_event_store() -> EventStore:
    """Drop singleton (tests). Closes Postgres connection if owned."""
    global _STORE, _PG_STORE
    if _PG_STORE is not None:
        _PG_STORE.close()
    _STORE = None
    _PG_STORE = None
    return get_event_store()
