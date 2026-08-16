"""crawl_policy — engineering self-protection (Amendment 003 / CONTENT_ENGINE §4).

Not a compliance gate: defaults are conservative to reduce IP ban risk.
Owner may raise concurrency / lower interval / disable throttling freely.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ailos_domain.content.errors import CrawlPolicyError

# Conservative defaults (Amendment 003).
DEFAULT_MAX_CONCURRENT = 1
DEFAULT_REQUEST_INTERVAL_SECONDS = 5.0
DEFAULT_MAX_URLS_PER_RUN = 20
DEFAULT_ENABLED = True


@dataclass(frozen=True, slots=True)
class CrawlPolicy:
    """Configurable crawl throttle — local-only, no robots/ToS pre-check."""

    max_concurrent: int = DEFAULT_MAX_CONCURRENT
    request_interval_seconds: float = DEFAULT_REQUEST_INTERVAL_SECONDS
    max_urls_per_run: int = DEFAULT_MAX_URLS_PER_RUN
    enabled: bool = DEFAULT_ENABLED

    def __post_init__(self) -> None:
        if self.max_concurrent < 0:
            raise CrawlPolicyError("max_concurrent must be >= 0")
        if self.request_interval_seconds < 0:
            raise CrawlPolicyError("request_interval_seconds must be >= 0")
        if self.max_urls_per_run < 0:
            raise CrawlPolicyError("max_urls_per_run must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_concurrent": self.max_concurrent,
            "request_interval_seconds": self.request_interval_seconds,
            "max_urls_per_run": self.max_urls_per_run,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CrawlPolicy:
        return cls(
            max_concurrent=int(data.get("max_concurrent", DEFAULT_MAX_CONCURRENT)),
            request_interval_seconds=float(
                data.get("request_interval_seconds", DEFAULT_REQUEST_INTERVAL_SECONDS)
            ),
            max_urls_per_run=int(data.get("max_urls_per_run", DEFAULT_MAX_URLS_PER_RUN)),
            enabled=bool(data.get("enabled", DEFAULT_ENABLED)),
        )


def default_crawl_policy() -> CrawlPolicy:
    return CrawlPolicy()
