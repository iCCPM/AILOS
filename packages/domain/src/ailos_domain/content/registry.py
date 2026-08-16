"""Site source registry — free extend, no whitelist (Amendment 003)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.content.errors import SiteSourceError


@dataclass(slots=True)
class SiteSource:
    """Registered crawl origin — local storage only."""

    id: UUID
    name: str
    base_url: str
    enabled: bool
    created_at: datetime
    notes: str | None = None
    smart_extract: bool = False  # TP-34: browser-use intelligent extraction

    def __post_init__(self) -> None:
        if self.created_at.tzinfo is None:
            raise SiteSourceError("created_at must be timezone-aware")
        if not self.name.strip():
            raise SiteSourceError("name required")
        if not self.base_url.strip():
            raise SiteSourceError("base_url required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "name": self.name,
            "base_url": self.base_url,
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat(),
            "notes": self.notes,
            "smart_extract": bool(self.smart_extract),
        }


@dataclass
class SiteSourceRegistry:
    """CRUD registry — sources may be freely added / removed."""

    _by_id: dict[UUID, SiteSource] = field(default_factory=dict)

    def add(
        self,
        *,
        name: str,
        base_url: str,
        enabled: bool = True,
        notes: str | None = None,
        smart_extract: bool = False,
        source_id: UUID | None = None,
        created_at: datetime | None = None,
    ) -> SiteSource:
        sid = source_id or uuid4()
        if sid in self._by_id:
            raise SiteSourceError(f"duplicate site_source id {sid}")
        src = SiteSource(
            id=sid,
            name=name,
            base_url=base_url.rstrip("/"),
            enabled=enabled,
            created_at=created_at or datetime.now(UTC),
            notes=notes,
            smart_extract=bool(smart_extract),
        )
        self._by_id[sid] = src
        return src

    def remove(self, source_id: UUID) -> None:
        if source_id not in self._by_id:
            raise SiteSourceError(f"unknown site_source {source_id}")
        del self._by_id[source_id]

    def get(self, source_id: UUID) -> SiteSource | None:
        return self._by_id.get(source_id)

    def require(self, source_id: UUID) -> SiteSource:
        src = self.get(source_id)
        if src is None:
            raise SiteSourceError(f"unknown site_source {source_id}")
        return src

    def set_enabled(self, source_id: UUID, enabled: bool) -> SiteSource:
        src = self.require(source_id)
        src.enabled = enabled
        return src

    def set_smart_extract(self, source_id: UUID, smart_extract: bool) -> SiteSource:
        src = self.require(source_id)
        src.smart_extract = bool(smart_extract)
        return src

    def list_all(self) -> tuple[SiteSource, ...]:
        return tuple(sorted(self._by_id.values(), key=lambda s: str(s.id)))

    def list_enabled(self) -> tuple[SiteSource, ...]:
        return tuple(s for s in self.list_all() if s.enabled)
