"""Pluggable fetcher ports — CI must stay offline (TP-21)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class FetchResult:
    """Single URL fetch outcome (local stub / recorded fixture only in tests)."""

    url: str
    body_text: str
    content_type: str = "text/plain"
    status_code: int = 200
    meta: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.meta is not None:
            object.__setattr__(self, "meta", dict(self.meta))


class ContentFetcher(Protocol):
    """Fetch open pages — real network implementations are out of CI."""

    def fetch(self, url: str) -> FetchResult: ...

    def list_candidate_urls(self, base_url: str) -> Sequence[str]: ...


@dataclass
class StubFetcher:
    """Deterministic offline fetcher — recorded fixtures only; never opens sockets."""

    pages: Mapping[str, FetchResult] = field(default_factory=dict)
    listings: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    def fetch(self, url: str) -> FetchResult:
        if url not in self.pages:
            raise KeyError(f"stub has no recorded page for {url!r}")
        return self.pages[url]

    def list_candidate_urls(self, base_url: str) -> Sequence[str]:
        return self.listings.get(base_url, ())
