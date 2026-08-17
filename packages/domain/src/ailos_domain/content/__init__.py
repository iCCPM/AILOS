"""Content Engine — unified ingestion pipeline + idle crawl (TP-21/26).

Authority: docs/AILOS_CONTENT_ENGINE.md + Amendment 003.
"""

from ailos_domain.content.crawl_policy import (
    DEFAULT_ENABLED,
    DEFAULT_MAX_CONCURRENT,
    DEFAULT_MAX_URLS_PER_RUN,
    DEFAULT_REQUEST_INTERVAL_SECONDS,
    CrawlPolicy,
    default_crawl_policy,
)
from ailos_domain.content.discovery import (
    DiscoveredSiteCandidate,
    SiteDiscoveryBuffer,
    SiteSearchProvider,
    StubSiteSearchProvider,
)
from ailos_domain.content.errors import (
    ContentError,
    CrawlPolicyError,
    DuplicateFingerprintError,
    PipelineError,
    QualityReviewRejected,
    SchedulerIdleError,
    SelectionRejected,
    SiteSourceError,
)
from ailos_domain.content.fingerprint import normalize_stem, stem_fingerprint
from ailos_domain.content.fixtures import (
    FIXTURE_BASE,
    PAGE_V1,
    PAGE_V1_DUP,
    PAGE_V2,
    STEM_V1,
    STEM_V2,
    load_recorded_fetcher,
)
from ailos_domain.content.models import (
    PIPELINE_ORDER,
    ContentItem,
    ContentItemStore,
    ParsedPayload,
    PipelineStatus,
    QuestionProjection,
    SourceLayer,
    new_content_item_id,
    new_question_id,
    utc_now,
)
from ailos_domain.content.phase1_bank import (
    new_phase1_content_store,
    seed_phase1_published_questions,
)
from ailos_domain.content.pipeline import (
    EVENT_CONTENT_PUBLISHED,
    ContentPipeline,
    TaggingInput,
)
from ailos_domain.content.ports import ContentFetcher, FetchResult, StubFetcher
from ailos_domain.content.progress import build_content_progress
from ailos_domain.content.qa import QualityReviewResult, review_content_item
from ailos_domain.content.question_bank import (
    AttemptSummary,
    build_attempt_summaries,
    build_question_bank,
    inventory_status_for,
)
from ailos_domain.content.registry import SiteSource, SiteSourceRegistry
from ailos_domain.content.scheduler import (
    CrawlFetchLogEntry,
    CrawlScheduler,
    IdleWindow,
    default_idle_windows,
)
from ailos_domain.content.selector import ItemSelector
from ailos_domain.content.service import ContentEngine

__all__ = [
    "DEFAULT_ENABLED",
    "DEFAULT_MAX_CONCURRENT",
    "DEFAULT_MAX_URLS_PER_RUN",
    "DEFAULT_REQUEST_INTERVAL_SECONDS",
    "EVENT_CONTENT_PUBLISHED",
    "FIXTURE_BASE",
    "PAGE_V1",
    "PAGE_V1_DUP",
    "PAGE_V2",
    "PIPELINE_ORDER",
    "STEM_V1",
    "STEM_V2",
    "ContentEngine",
    "ContentError",
    "ContentFetcher",
    "ContentItem",
    "ContentItemStore",
    "ContentPipeline",
    "CrawlFetchLogEntry",
    "CrawlPolicy",
    "CrawlPolicyError",
    "CrawlScheduler",
    "DiscoveredSiteCandidate",
    "DuplicateFingerprintError",
    "FetchResult",
    "IdleWindow",
    "ItemSelector",
    "ParsedPayload",
    "PipelineError",
    "PipelineStatus",
    "QualityReviewRejected",
    "QualityReviewResult",
    "QuestionProjection",
    "SchedulerIdleError",
    "SelectionRejected",
    "SiteDiscoveryBuffer",
    "SiteSearchProvider",
    "SiteSource",
    "SiteSourceError",
    "SiteSourceRegistry",
    "SourceLayer",
    "StubFetcher",
    "StubSiteSearchProvider",
    "TaggingInput",
    "AttemptSummary",
    "build_attempt_summaries",
    "build_content_progress",
    "build_question_bank",
    "default_crawl_policy",
    "default_idle_windows",
    "inventory_status_for",
    "load_recorded_fetcher",
    "new_content_item_id",
    "new_phase1_content_store",
    "new_question_id",
    "normalize_stem",
    "review_content_item",
    "seed_phase1_published_questions",
    "stem_fingerprint",
    "utc_now",
]
