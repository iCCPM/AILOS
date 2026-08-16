"""Content Engine errors (TP-21)."""


class ContentError(ValueError):
    """Base content-engine error."""


class PipelineError(ContentError):
    """Illegal pipeline step or missing prerequisite."""


class QualityReviewRejected(ContentError):
    """QA gate failed — item must not be selected."""


class SelectionRejected(ContentError):
    """Item Selector refused an unpublished / unreviewed item."""


class DuplicateFingerprintError(ContentError):
    """Fingerprint already maps to a published item."""


class SiteSourceError(ContentError):
    """Site source registry mutation / lookup failure."""


class SchedulerIdleError(ContentError):
    """Crawl attempted outside configured idle windows."""


class CrawlPolicyError(ContentError):
    """Invalid crawl_policy configuration."""
