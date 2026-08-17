"""Content Engine service — crawl → pipeline → select (TP-21/26)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.content.crawl_policy import CrawlPolicy, default_crawl_policy
from ailos_domain.content.discovery import (
    DiscoveredSiteCandidate,
    SiteDiscoveryBuffer,
    SiteSearchProvider,
    StubSiteSearchProvider,
)
from ailos_domain.content.models import (
    ContentItem,
    ContentItemStore,
    QuestionProjection,
    SourceLayer,
)
from ailos_domain.content.pipeline import ContentPipeline, TaggingInput
from ailos_domain.content.ports import ContentFetcher
from ailos_domain.content.progress import build_content_progress
from ailos_domain.content.registry import SiteSource, SiteSourceRegistry
from ailos_domain.content.scheduler import (
    CrawlFetchLogEntry,
    CrawlScheduler,
    IdleWindow,
    default_idle_windows,
)
from ailos_domain.content.selector import ItemSelector
from ailos_domain.events.store import EventStore
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.subjects import Subject


@dataclass
class ContentEngine:
    """Facade wiring registry + scheduler + pipeline + selector + discovery."""

    graph: KnowledgeGraph
    store: ContentItemStore = field(default_factory=ContentItemStore)
    registry: SiteSourceRegistry = field(default_factory=SiteSourceRegistry)
    event_store: EventStore | None = None
    fetcher: ContentFetcher | None = None
    policy: CrawlPolicy = field(default_factory=default_crawl_policy)
    idle_windows: tuple[IdleWindow, ...] = field(default_factory=default_idle_windows)
    default_subject: str = Subject.MATHEMATICS.value
    search_provider: SiteSearchProvider | None = None
    # True for runtime httpx; CI leaves False (StubFetcher + recorded fixtures).
    live_throttle: bool = False
    # TP-27: optional sink to persist crawl_fetch_log (+ site_source) to Postgres.
    on_site_source_changed: Callable[[SiteSource], None] | None = None
    on_fetch_logs_changed: (
        Callable[[tuple[CrawlFetchLogEntry, ...]], None] | None
    ) = None

    def __post_init__(self) -> None:
        self.pipeline = ContentPipeline(
            store=self.store,
            graph=self.graph,
            event_store=self.event_store,
        )
        self.selector = ItemSelector(store=self.store)
        self.discovery = SiteDiscoveryBuffer(
            provider=self.search_provider or StubSiteSearchProvider()
        )
        self.scheduler: CrawlScheduler | None = None
        if self.fetcher is not None:
            self.scheduler = CrawlScheduler(
                registry=self.registry,
                fetcher=self.fetcher,
                policy=self.policy,
                idle_windows=self.idle_windows,
                live_throttle=self.live_throttle,
            )

    # --- site source CRUD -------------------------------------------------------

    def add_site_source(
        self,
        *,
        name: str,
        base_url: str,
        enabled: bool = True,
        notes: str | None = None,
        smart_extract: bool = False,
    ) -> SiteSource:
        src = self.registry.add(
            name=name,
            base_url=base_url,
            enabled=enabled,
            notes=notes,
            smart_extract=smart_extract,
        )
        if self.on_site_source_changed is not None:
            self.on_site_source_changed(src)
        return src

    def set_site_smart_extract(
        self, source_id: UUID, *, smart_extract: bool
    ) -> SiteSource:
        src = self.registry.set_smart_extract(source_id, smart_extract)
        if self.on_site_source_changed is not None:
            self.on_site_source_changed(src)
        return src

    def remove_site_source(self, source_id: UUID) -> None:
        self.registry.remove(source_id)

    def list_site_sources(self) -> tuple[SiteSource, ...]:
        return self.registry.list_all()

    def set_crawl_policy(self, policy: CrawlPolicy) -> None:
        self.policy = policy
        if self.scheduler is not None:
            self.scheduler.set_policy(policy)

    def set_idle_windows(self, windows: Sequence[IdleWindow]) -> None:
        self.idle_windows = tuple(windows)
        if self.scheduler is not None:
            self.scheduler.set_idle_windows(windows)

    # --- discovery (TP-26) ------------------------------------------------------

    def discover_site_sources(
        self, query: str, *, limit: int = 10
    ) -> tuple[DiscoveredSiteCandidate, ...]:
        """Search only — candidates stay out of site_source until confirm."""
        return self.discovery.discover(query, limit=limit)

    def list_discovery_candidates(self) -> tuple[DiscoveredSiteCandidate, ...]:
        return self.discovery.list_candidates()

    def confirm_discovered_site_source(
        self,
        discovery_id: UUID,
        *,
        enabled: bool = True,
        notes: str | None = None,
    ) -> SiteSource:
        """Move a discovery candidate into the registry (explicit confirm)."""
        hit = self.discovery.pop(discovery_id)
        return self.add_site_source(
            name=hit.name,
            base_url=hit.base_url,
            enabled=enabled,
            notes=notes if notes is not None else hit.snippet,
        )

    def site_discovery_query(self) -> dict[str, Any]:
        return {
            "candidates": [c.to_dict() for c in self.list_discovery_candidates()],
            "provider": getattr(self.discovery.provider, "provider_id", "unknown"),
        }

    def content_progress(self, *, recent_n: int = 20) -> dict[str, Any]:
        logs = self.scheduler.fetch_log if self.scheduler is not None else []
        return build_content_progress(
            registry=self.registry,
            store=self.store,
            fetch_log=logs,
            recent_n=recent_n,
        )

    def question_bank(
        self,
        *,
        attempt_summaries: Mapping[str, Any] | None = None,
        inventory_status: str | None = None,
        l1_id: str | None = None,
        l2_id: str | None = None,
        l3_id: str | None = None,
        l4_id: str | None = None,
        item_kind: str | None = None,
        source_layer: str | None = None,
        difficulty_band: str | None = None,
        subject: str | None = None,
        q: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Settings「题库」read model — ContentItem + KP chain + attempt rollup."""
        from ailos_domain.content.question_bank import (
            AttemptSummary,
            build_question_bank,
        )

        summaries: dict[str, AttemptSummary] | None = None
        if attempt_summaries:
            summaries = {}
            for k, v in attempt_summaries.items():
                if isinstance(v, AttemptSummary):
                    summaries[k] = v
                elif isinstance(v, Mapping):
                    summaries[k] = AttemptSummary(
                        attempt_count=int(v.get("attempt_count") or 0),
                        correct_count=int(v.get("correct_count") or 0),
                        incorrect_count=int(v.get("incorrect_count") or 0),
                        last_elapsed_ms=(
                            int(v["last_elapsed_ms"])
                            if v.get("last_elapsed_ms") is not None
                            else None
                        ),
                        avg_elapsed_ms=(
                            float(v["avg_elapsed_ms"])
                            if v.get("avg_elapsed_ms") is not None
                            else None
                        ),
                        last_is_correct=(
                            v["last_is_correct"]
                            if isinstance(v.get("last_is_correct"), bool)
                            else None
                        ),
                        last_response=(
                            str(v["last_response"])
                            if v.get("last_response") is not None
                            else None
                        ),
                        last_hint_level=(
                            int(v["last_hint_level"])
                            if v.get("last_hint_level") is not None
                            else None
                        ),
                    )
        return build_question_bank(
            self.store,
            self.graph,
            attempt_summaries=summaries,
            inventory_status=inventory_status,
            l1_id=l1_id,
            l2_id=l2_id,
            l3_id=l3_id,
            l4_id=l4_id,
            item_kind=item_kind,
            source_layer=source_layer,
            difficulty_band=difficulty_band,
            subject=subject,
            q=q,
            limit=limit,
            offset=offset,
        )

    # --- manual paste fallback --------------------------------------------------

    def ingest_paste(
        self,
        *,
        text: str,
        source_url: str | None = None,
        source_layer: SourceLayer = SourceLayer.INTERNET,
        subject: str | None = None,
    ) -> ContentItem:
        return self.pipeline.ingest_text(
            text=text,
            source_layer=source_layer,
            subject=subject or self.default_subject,
            source_url=source_url,
        )

    def publish_with_tags(
        self,
        item_id: UUID,
        tagging: TaggingInput,
    ) -> tuple[ContentItem, QuestionProjection | None]:
        return self.pipeline.run_to_publish(item_id, tagging)

    # --- scheduled crawl --------------------------------------------------------

    def crawl_and_ingest(
        self,
        *,
        now: datetime,
        tagging_for_url: dict[str, TaggingInput] | None = None,
        default_tagging: TaggingInput | None = None,
        skip_idle_check: bool = False,
        trigger_source: str = "auto",
    ) -> list[ContentItem]:
        """Run scheduler then ingest each fetch into the pipeline.

        Auto path is idle-gated. TP-30 manual path may set ``skip_idle_check``
        and ``trigger_source="manual"`` while still honouring crawl_policy.
        Items stop at ingested unless tagging is supplied — callers typically
        call ``publish_with_tags`` per item. When tagging is provided, runs
        through publish (duplicates become DUPLICATE_REJECTED).
        """
        if self.scheduler is None:
            raise RuntimeError("ContentEngine.fetcher required for crawl_and_ingest")
        pages = self.scheduler.run_once(
            now=now,
            skip_idle_check=skip_idle_check,
            trigger_source=trigger_source,
        )
        created: list[ContentItem] = []
        for page in pages:
            # Resolve site_source_id from registry by URL prefix match.
            site_id = None
            for src in self.registry.list_enabled():
                if page.url.startswith(src.base_url):
                    site_id = src.id
                    break
            item = self.pipeline.ingest_text(
                text=page.body_text,
                source_layer=SourceLayer.INTERNET,
                subject=self.default_subject,
                source_url=page.url,
                collected_at=now,
                site_source_id=site_id,
                created_at=now,
            )
            # TP-27: crawl_fetch_log.content_item_id backfill (log → Item).
            self.scheduler.backfill_content_item_id(
                url=page.url, content_item_id=item.id
            )
            tagging = None
            if tagging_for_url and page.url in tagging_for_url:
                tagging = tagging_for_url[page.url]
            elif default_tagging is not None:
                tagging = default_tagging
            if tagging is not None:
                item, _q = self.pipeline.run_to_publish(item.id, tagging)
            created.append(item)
        if self.on_fetch_logs_changed is not None:
            self.on_fetch_logs_changed(tuple(self.scheduler.fetch_log))
        return created

    def select_item(
        self,
        *,
        knowledge_point_ids: Sequence[str],
        competency: str | None = None,
    ) -> QuestionProjection | None:
        return self.selector.select(
            knowledge_point_ids=knowledge_point_ids,
            competency=competency,
        )

    def park_ai_draft(
        self,
        *,
        content_body: str,
        knowledge_point_ids: Sequence[str],
        competency: str = "apply",
        subject: str | None = None,
    ) -> ContentItem:
        """Generating → ParkContentDraft only — never auto-publishes."""
        return self.pipeline.park_ai_draft(
            content_body=content_body,
            subject=subject or self.default_subject,
            knowledge_point_ids=knowledge_point_ids,
            competency=competency,
        )
