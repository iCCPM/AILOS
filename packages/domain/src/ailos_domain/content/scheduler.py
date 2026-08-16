"""Idle-window crawl scheduler + fetch log (Amendment 003 / TP-21)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, time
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
        }


@dataclass
class CrawlScheduler:
    """Runs only inside configured idle windows; respects crawl_policy."""

    registry: SiteSourceRegistry
    fetcher: ContentFetcher
    policy: CrawlPolicy = field(default_factory=default_crawl_policy)
    idle_windows: tuple[IdleWindow, ...] = field(default_factory=default_idle_windows)
    fetch_log: list[CrawlFetchLogEntry] = field(default_factory=list)
    # Simulated last-request clock for interval enforcement (deterministic).
    _last_request_at: datetime | None = None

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

    def _respect_interval(self, now: datetime) -> None:
        """Deterministic interval gate — no sleep; raises if too soon."""
        if not self.policy.enabled:
            return
        if self.policy.request_interval_seconds <= 0:
            return
        if self._last_request_at is None:
            return
        elapsed = (now - self._last_request_at).total_seconds()
        if elapsed < self.policy.request_interval_seconds:
            raise SchedulerIdleError(
                f"crawl_policy interval not met: elapsed={elapsed}s "
                f"< {self.policy.request_interval_seconds}s"
            )

    def run_once(
        self,
        *,
        now: datetime,
        site_source: SiteSource | None = None,
    ) -> list[FetchResult]:
        """Fetch candidate URLs for one (or all enabled) sources if idle.

        Returns raw FetchResults — caller feeds ContentPipeline.ingest_*.
        Never opens real network sockets (fetcher is injectable).
        """
        self.assert_idle(now)
        if not self.policy.enabled:
            return []

        sources: Sequence[SiteSource]
        if site_source is not None:
            sources = (site_source,)
        else:
            sources = self.registry.list_enabled()

        results: list[FetchResult] = []
        for src in sources:
            urls = list(self.fetcher.list_candidate_urls(src.base_url))
            if self.policy.max_urls_per_run > 0:
                urls = urls[: self.policy.max_urls_per_run]
            # max_concurrent is an engineering cap; sequential in this MVP.
            for url in urls:
                started = now
                try:
                    self._respect_interval(now)
                    page = self.fetcher.fetch(url)
                    self._last_request_at = now
                    results.append(page)
                    self.fetch_log.append(
                        CrawlFetchLogEntry(
                            id=uuid4(),
                            site_source_id=src.id,
                            url=url,
                            started_at=started,
                            finished_at=now,
                            status="ok",
                        )
                    )
                except SchedulerIdleError as exc:
                    self.fetch_log.append(
                        CrawlFetchLogEntry(
                            id=uuid4(),
                            site_source_id=src.id,
                            url=url,
                            started_at=started,
                            finished_at=now,
                            status="skipped_policy",
                            detail=str(exc),
                        )
                    )
                    break
                except Exception as exc:  # noqa: BLE001 — log and continue
                    self.fetch_log.append(
                        CrawlFetchLogEntry(
                            id=uuid4(),
                            site_source_id=src.id,
                            url=url,
                            started_at=started,
                            finished_at=now,
                            status="error",
                            detail=str(exc),
                        )
                    )
        return results
