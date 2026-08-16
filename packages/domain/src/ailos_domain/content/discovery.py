"""Site source discovery — pluggable search; CI uses stub (TP-26).

Candidates live only in a discovery buffer. They enter ``site_source``
registry solely via explicit confirm (ConfirmDiscoveredSiteSource / AddSiteSource).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

from ailos_domain.content.errors import SiteSourceError


@dataclass(frozen=True, slots=True)
class DiscoveredSiteCandidate:
    """Search hit — not registered until confirmed."""

    id: UUID
    name: str
    base_url: str
    snippet: str | None
    discovered_at: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "name": self.name,
            "base_url": self.base_url,
            "snippet": self.snippet,
            "discovered_at": self.discovered_at.isoformat(),
        }


class SiteSearchProvider(Protocol):
    """Pluggable search backend — CI must use StubSiteSearchProvider."""

    @property
    def provider_id(self) -> str: ...

    def search(
        self, query: str, *, limit: int = 10
    ) -> Sequence[DiscoveredSiteCandidate]: ...


@dataclass
class StubSiteSearchProvider:
    """Deterministic offline discovery — never opens sockets."""

    provider_id: str = "stub"

    def search(
        self, query: str, *, limit: int = 10
    ) -> Sequence[DiscoveredSiteCandidate]:
        q = query.strip()
        if not q:
            return ()
        slug = "".join(ch if ch.isalnum() else "-" for ch in q.lower()).strip("-") or "q"
        now = datetime.now(UTC)
        hits: list[DiscoveredSiteCandidate] = []
        for i in range(max(1, min(limit, 3))):
            hits.append(
                DiscoveredSiteCandidate(
                    id=uuid4(),
                    name=f"stub:{q}" if i == 0 else f"stub:{q}#{i + 1}",
                    base_url=f"https://fixtures.ailos.local/discover/{slug}-{i + 1}",
                    snippet=f"CI stub candidate for {q!r} ({i + 1})",
                    discovered_at=now,
                )
            )
        return tuple(hits)


@dataclass
class SiteDiscoveryBuffer:
    """In-memory discovery candidates — never auto-written to registry."""

    provider: SiteSearchProvider = field(default_factory=StubSiteSearchProvider)
    _by_id: dict[UUID, DiscoveredSiteCandidate] = field(default_factory=dict)

    def discover(self, query: str, *, limit: int = 10) -> tuple[DiscoveredSiteCandidate, ...]:
        hits = tuple(self.provider.search(query, limit=limit))
        for hit in hits:
            self._by_id[hit.id] = hit
        return hits

    def list_candidates(self) -> tuple[DiscoveredSiteCandidate, ...]:
        return tuple(
            sorted(self._by_id.values(), key=lambda c: c.discovered_at, reverse=True)
        )

    def get(self, discovery_id: UUID) -> DiscoveredSiteCandidate | None:
        return self._by_id.get(discovery_id)

    def require(self, discovery_id: UUID) -> DiscoveredSiteCandidate:
        hit = self.get(discovery_id)
        if hit is None:
            raise SiteSourceError(f"unknown discovery candidate {discovery_id}")
        return hit

    def pop(self, discovery_id: UUID) -> DiscoveredSiteCandidate:
        hit = self.require(discovery_id)
        del self._by_id[discovery_id]
        return hit

    def clear(self) -> None:
        self._by_id.clear()
