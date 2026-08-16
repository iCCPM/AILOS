"""Idle-window crawl scheduler + fetch log (Amendment 003 / TP-21/26)."""

from __future__ import annotations

import threading
import time as time_mod
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, time
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.content.crawl_policy import CrawlPolicy, default_crawl_policy
from ailos_domain.content.errors import SchedulerIdleError
from ailos_domain.content.ports import ContentFetcher, FetchResult
from ailos_domain.content.registry import SiteSource, SiteSourceRegistry


@dataclass(frozen=True, slots=True)
class IdleWindow:
    """Local-time idle window when crawler may run (inclusive start, exclusive end)."""

    start: time
    end: time
    label: str | None = None

    def contains(self, t: time) -> bool:
        """True when ``t`` falls inside [start, end). Handles overnight windows."""
        if self.start == self.end:
            return True  # full-day window
        if self.start < self.end:
            return self.start <= t < self.end
        # overnight e.g. 22:00–06:00
        return t >= self.start or t < self.end

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": self.start.isoformat(timespec="minutes"),
            "end": self.end.isoformat(timespec="minutes"),
            "label": self.label,
        }


def default_idle_windows() -> tuple[IdleWindow, ...]:
    """Conservative default: late-night local idle (02:00–06:00)."""
    return (IdleWindow(start=time(2, 0), end=time(6, 0), label="night_idle"),)


@dataclass(frozen=True, slots=True)
class CrawlFetchLogEntry:
    """Per-URL crawl attempt — retained for provenance / later deletion."""

    id: UUID
    site_source_id: UUID
    url: str
    started_at: datetime
    finished_at: datetime
    status: str  # ok / skipped_idle / skipped_policy / error / duplicate_skip
    detail: str | None = None
    content_item_id: UUID | None = None
    # TP-30: operator manual vs auto scheduler (infrastructure provenance).
    trigger_source: str = "auto"  # manual | auto

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "site_source_id": str(self.site_source_id),
            "url": self.url,
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat(),
            "status": self.status,
            "detail": self.detail,
            "content_item_id": (
                str(self.content_item_id) if self.content_item_id else None
            ),
            "trigger_source": self.trigger_source,
        }


@dataclass
class CrawlScheduler:
    """Runs only inside configured idle windows; respects crawl_policy."""

    registry: SiteSourceRegistry
    fetcher: ContentFetcher
    policy: CrawlPolicy = field(default_factory=default_crawl_policy)
    idle_windows: tuple[IdleWindow, ...] = field(default_factory=default_idle_windows)
    fetch_log: list[CrawlFetchLogEntry] = field(default_factory=list)
    # When True (live httpx), sleep to honour interval; CI keeps False (deterministic).
    live_throttle: bool = False
    # Simulated last-request clock for interval enforcement (deterministic).
    _last_request_at: datetime | None = None
    _throttle_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def is_idle_now(self, now: datetime) -> bool:
        if now.tzinfo is None:
            raise SchedulerIdleError("now must be timezone-aware")
        # Wall-clock HH:MM:SS from the injected instant (tests supply UTC).
        t = time(now.hour, now.minute, now.second)
        return any(w.contains(t) for w in self.idle_windows)

    def assert_idle(self, now: datetime) -> None:
        if not self.is_idle_now(now):
            raise SchedulerIdleError(
                f"crawl refused outside idle windows at {now.isoformat()}"
            )

    def set_policy(self, policy: CrawlPolicy) -> None:
        self.policy = policy

    def set_idle_windows(self, windows: Sequence[IdleWindow]) -> None:
        self.idle_windows = tuple(windows)

    def _respect_interval(self, now: datetime) -> datetime:
        """Enforce crawl_policy.request_interval_seconds.

        Live mode sleeps; CI/deterministic mode raises if the injected clock
        has not advanced far enough (tests typically set interval=0).
        """
        if not self.policy.enabled:
            return now
        if self.policy.request_interval_seconds <= 0:
            return now
        if self._last_request_at is None:
            return now
        elapsed = (now - self._last_request_at).total_seconds()
        remaining = self.policy.request_interval_seconds - elapsed
        if remaining <= 0:
            return now
        if self.live_throttle:
            time_mod.sleep(remaining)
            return datetime.now(UTC)
        raise SchedulerIdleError(
            f"crawl_policy interval not met: elapsed={elapsed}s "
            f"< {self.policy.request_interval_seconds}s"
        )

    def _fetch_one(
        self,
        *,
        src: SiteSource,
        url: str,
        now: datetime,
        trigger_source: str = "auto",
    ) -> tuple[FetchResult | None, CrawlFetchLogEntry]:
        started = now
        try:
            with self._throttle_lock:
                effective = self._respect_interval(now)
                # Reserve slot before network I/O so concurrent workers honour interval.
                self._last_request_at = (
                    datetime.now(UTC) if self.live_throttle else effective
                )
            page = self.fetcher.fetch(url)
            finished = datetime.now(UTC) if self.live_throttle else effective
            entry = CrawlFetchLogEntry(
                id=uuid4(),
                site_source_id=src.id,
                url=url,
                started_at=started,
                finished_at=finished,
                status="ok",
                trigger_source=trigger_source,
            )
            return page, entry
        except SchedulerIdleError as exc:
            return None, CrawlFetchLogEntry(
                id=uuid4(),
                site_source_id=src.id,
                url=url,
                started_at=started,
                finished_at=now,
                status="skipped_policy",
                detail=str(exc),
                trigger_source=trigger_source,
            )
        except Exception as exc:  # noqa: BLE001 — log and continue
            return None, CrawlFetchLogEntry(
                id=uuid4(),
                site_source_id=src.id,
                url=url,
                started_at=started,
                finished_at=now,
                status="error",
                detail=str(exc),
                trigger_source=trigger_source,
            )

    def run_once(
        self,
        *,
        now: datetime,
        site_source: SiteSource | None = None,
        skip_idle_check: bool = False,
        trigger_source: str = "auto",
    ) -> list[FetchResult]:
        """Fetch candidate URLs for one (or all enabled) sources if idle.

        Returns raw FetchResults — caller feeds ContentPipeline.ingest_*.
        Fetcher is injectable (StubFetcher in CI; httpx at runtime).
        Honours crawl_policy.max_concurrent and request_interval_seconds.
        TP-30: ``skip_idle_check=True`` for operator manual trigger only;
        auto scheduler must keep the default (idle-gated).
        """
        if not skip_idle_check:
            self.assert_idle(now)
        if not self.policy.enabled:
            return []

        source_tag = trigger_source if trigger_source in {"manual", "auto"} else "auto"

        sources: Sequence[SiteSource]
        if site_source is not None:
            sources = (site_source,)
        else:
            sources = self.registry.list_enabled()

        results: list[FetchResult] = []
        workers = max(1, self.policy.max_concurrent)

        for src in sources:
            urls = list(self.fetcher.list_candidate_urls(src.base_url))
            if self.policy.max_urls_per_run > 0:
                urls = urls[: self.policy.max_urls_per_run]
            if workers == 1 or not self.live_throttle:
                for url in urls:
                    page, entry = self._fetch_one(
                        src=src, url=url, now=now, trigger_source=source_tag
                    )
                    self.fetch_log.append(entry)
                    if entry.status == "skipped_policy":
                        break
                    if page is not None:
                        results.append(page)
                continue

            # Live concurrent path — semaphore via thread pool size.
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(
                        self._fetch_one,
                        src=src,
                        url=url,
                        now=now,
                        trigger_source=source_tag,
                    ): url
                    for url in urls
                }
                for fut in as_completed(futures):
                    page, entry = fut.result()
                    self.fetch_log.append(entry)
                    if page is not None:
                        results.append(page)
        return results

    def backfill_content_item_id(
        self, *, url: str, content_item_id: UUID
    ) -> CrawlFetchLogEntry | None:
        """TP-27: after ingest, attach content_item_id to the matching ok log."""
        for idx in range(len(self.fetch_log) - 1, -1, -1):
            entry = self.fetch_log[idx]
            if (
                entry.url == url
                and entry.status == "ok"
                and entry.content_item_id is None
            ):
                updated = replace(entry, content_item_id=content_item_id)
                self.fetch_log[idx] = updated
                return updated
        return None
