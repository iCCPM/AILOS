"""In-process asyncio crawl loop — idle-window gated run_once (TP-27).

Default: enabled outside pytest unless ``AILOS_CRAWL_LOOP=0``.
Does not start when policy disabled or outside idle windows (no fetch I/O).
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ailos_domain.content.errors import SchedulerIdleError

_loop_task: asyncio.Task[None] | None = None
_STATE: CrawlLoopState | None = None


@dataclass
class CrawlLoopState:
    """Console-visible scheduler status (not domain Evidence)."""

    enabled: bool = True
    last_started_at: datetime | None = None
    last_finished_at: datetime | None = None
    last_status: str = "idle"  # idle | running | ok | skipped_idle | skipped_policy | error
    last_fetch_count: int = 0
    last_ingest_count: int = 0
    last_error: str | None = None
    tick_seconds: float = 30.0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "last_started_at": (
                self.last_started_at.isoformat() if self.last_started_at else None
            ),
            "last_finished_at": (
                self.last_finished_at.isoformat() if self.last_finished_at else None
            ),
            "last_status": self.last_status,
            "last_fetch_count": self.last_fetch_count,
            "last_ingest_count": self.last_ingest_count,
            "last_error": self.last_error,
            "tick_seconds": self.tick_seconds,
        }


def get_crawl_loop_state() -> CrawlLoopState:
    global _STATE
    if _STATE is None:
        _STATE = CrawlLoopState(enabled=_default_enabled())
    return _STATE


def reset_crawl_loop_state() -> CrawlLoopState:
    global _STATE
    _STATE = CrawlLoopState(enabled=_default_enabled())
    return _STATE


def _default_enabled() -> bool:
    raw = os.environ.get("AILOS_CRAWL_LOOP", "").strip().lower()
    if raw in {"0", "false", "off", "no"}:
        return False
    if raw in {"1", "true", "on", "yes"}:
        return True
    # Pytest / CI stay offline unless explicitly enabled.
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    if os.environ.get("CI"):
        return False
    return True


def set_crawl_loop_enabled(enabled: bool) -> CrawlLoopState:
    state = get_crawl_loop_state()
    state.enabled = bool(enabled)
    return state


def note_console_error(detail: str, message: str | None = None) -> CrawlLoopState:
    """Surface discover/fetch failures in the console scheduler status panel."""
    state = get_crawl_loop_state()
    state.last_status = "error"
    state.last_error = f"{detail}: {message}" if message else detail
    state.last_finished_at = datetime.now(UTC)
    return state


async def run_crawl_tick(*, now: datetime | None = None) -> CrawlLoopState:
    """One scheduler tick — used by the loop and by tests."""
    from ailos_api.content_runtime import get_content_engine

    state = get_crawl_loop_state()
    async with state._lock:
        if not state.enabled:
            state.last_status = "idle"
            return state
        engine = get_content_engine()
        clock = now or datetime.now(UTC)
        if engine.scheduler is None:
            state.last_status = "error"
            state.last_error = "no scheduler (fetcher missing)"
            return state
        if not engine.policy.enabled:
            state.last_status = "skipped_policy"
            state.last_error = None
            return state
        if not engine.scheduler.is_idle_now(clock):
            # AC: outside idle window — do not initiate fetch.
            state.last_status = "skipped_idle"
            state.last_error = None
            return state
        state.last_status = "running"
        state.last_started_at = clock
        state.last_error = None
        log_before = len(engine.scheduler.fetch_log) if engine.scheduler else 0
        try:
            items = await asyncio.to_thread(
                engine.crawl_and_ingest,
                now=clock,
                trigger_source="auto",
            )
            state.last_ingest_count = len(items)
            logs = (
                engine.scheduler.fetch_log[log_before:]
                if engine.scheduler
                else ()
            )
            state.last_fetch_count = sum(1 for e in logs if e.status == "ok")
            state.last_status = "ok"
        except SchedulerIdleError as exc:
            state.last_status = "skipped_idle"
            state.last_error = str(exc)
            state.last_ingest_count = 0
        except Exception as exc:  # noqa: BLE001
            from ailos_api.http_fetcher import ContentFetchError
            from ailos_api.network_errors import classify_network_error

            if isinstance(exc, ContentFetchError):
                state.last_error = str(exc)
            else:
                detail, message = classify_network_error(exc, kind="fetch")
                state.last_error = f"{detail}: {message}"
            state.last_status = "error"
            state.last_ingest_count = 0
        finally:
            state.last_finished_at = datetime.now(UTC)
        return state


def run_manual_crawl_once_sync(*, now: datetime | None = None) -> dict[str, Any]:
    """TP-30 operator trigger — skips idle window; still respects crawl_policy.

    Sync entry for Command dispatch. Does not change TP-27 auto-loop AC:
    ``run_crawl_tick`` remains idle-gated. Live httpx still applies robots.txt.
    """
    from ailos_api.content_runtime import get_content_engine

    state = get_crawl_loop_state()
    engine = get_content_engine()
    clock = now or datetime.now(UTC)
    if engine.scheduler is None:
        return {
            "trigger_source": "manual",
            "status": "error",
            "fetch_count": 0,
            "ingest_count": 0,
            "error_count": 1,
            "errors": [
                {
                    "url": "",
                    "detail": "no scheduler (fetcher missing)",
                    "status": "error",
                }
            ],
            "started_at": None,
            "finished_at": datetime.now(UTC).isoformat(),
        }
    if not engine.policy.enabled:
        return {
            "trigger_source": "manual",
            "status": "skipped_policy",
            "fetch_count": 0,
            "ingest_count": 0,
            "error_count": 0,
            "errors": [],
            "started_at": None,
            "finished_at": datetime.now(UTC).isoformat(),
        }

    started = clock
    log_before = len(engine.scheduler.fetch_log)
    try:
        items = engine.crawl_and_ingest(
            now=clock,
            skip_idle_check=True,
            trigger_source="manual",
        )
        new_logs = engine.scheduler.fetch_log[log_before:]
        errors = [
            {"url": e.url, "detail": e.detail, "status": e.status}
            for e in new_logs
            if e.status == "error"
        ]
        summary = {
            "trigger_source": "manual",
            "status": "ok",
            "fetch_count": sum(1 for e in new_logs if e.status == "ok"),
            "ingest_count": len(items),
            "error_count": len(errors),
            "errors": errors,
            "started_at": started.isoformat(),
            "finished_at": datetime.now(UTC).isoformat(),
        }
        state.last_started_at = started
        state.last_finished_at = datetime.now(UTC)
        state.last_status = "ok"
        state.last_fetch_count = int(summary["fetch_count"])
        state.last_ingest_count = int(summary["ingest_count"])
        state.last_error = None
        return summary
    except Exception as exc:  # noqa: BLE001
        from ailos_api.http_fetcher import ContentFetchError
        from ailos_api.network_errors import classify_network_error

        finished = datetime.now(UTC)
        if isinstance(exc, ContentFetchError):
            detail = exc.detail
            err_text = str(exc)
        else:
            detail, message = classify_network_error(exc, kind="fetch")
            err_text = f"{detail}: {message}"
        state.last_started_at = started
        state.last_finished_at = finished
        state.last_status = "error"
        state.last_error = err_text
        state.last_fetch_count = 0
        state.last_ingest_count = 0
        return {
            "trigger_source": "manual",
            "status": "error",
            "fetch_count": 0,
            "ingest_count": 0,
            "error_count": 1,
            "errors": [
                {"url": "", "detail": detail, "status": "error", "message": err_text}
            ],
            "started_at": started.isoformat(),
            "finished_at": finished.isoformat(),
        }


async def run_manual_crawl_once(*, now: datetime | None = None) -> dict[str, Any]:
    """Async wrapper — holds the crawl-loop lock when available."""
    state = get_crawl_loop_state()
    async with state._lock:
        return await asyncio.to_thread(run_manual_crawl_once_sync, now=now)


async def _loop_forever() -> None:
    state = get_crawl_loop_state()
    while True:
        try:
            await run_crawl_tick()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — keep loop alive
            state.last_status = "error"
        await asyncio.sleep(max(5.0, float(state.tick_seconds)))


def start_crawl_loop() -> None:
    """Schedule background task on the running event loop (lifespan)."""
    global _loop_task
    if not _default_enabled() and not get_crawl_loop_state().enabled:
        return
    # Still allow start when tests explicitly enable after construction.
    state = get_crawl_loop_state()
    if _loop_task is not None and not _loop_task.done():
        return
    if not state.enabled and not _default_enabled():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    if not state.enabled:
        return
    _loop_task = loop.create_task(_loop_forever(), name="ailos-crawl-loop")


async def stop_crawl_loop() -> None:
    global _loop_task
    task = _loop_task
    _loop_task = None
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        return
