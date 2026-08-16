"""ContentItem / Question models — DATABASE_SCHEMA §4 + CONTENT_ENGINE (TP-21)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.content.errors import ContentError


class SourceLayer(StrEnum):
    """CONTENT_ENGINE §1 four layers."""

    OFFICIAL = "official"
    STUDENT = "student"
    INTERNET = "internet"
    AI = "ai"


class PipelineStatus(StrEnum):
    """Ordered pipeline statuses (CONTENT_ENGINE §2). Selection is not a status."""

    INGESTED = "ingested"
    OCR_DONE = "ocr_done"
    PARSED = "parsed"
    NORMALIZED = "normalized"
    TAGGED = "tagged"
    DEDUPED = "deduped"
    DIFFICULTY_ESTIMATED = "difficulty_estimated"
    REVIEW_PASSED = "review_passed"
    REVIEW_FAILED = "review_failed"
    DUPLICATE_REJECTED = "duplicate_rejected"
    PUBLISHED = "published"
    REJECTED = "rejected"
    PENDING_CONTENT_PIPELINE = "pending_content_pipeline"


# Steps that advance toward publish (Selection consumes published only).
PIPELINE_ORDER: tuple[PipelineStatus, ...] = (
    PipelineStatus.INGESTED,
    PipelineStatus.OCR_DONE,
    PipelineStatus.PARSED,
    PipelineStatus.NORMALIZED,
    PipelineStatus.TAGGED,
    PipelineStatus.DEDUPED,
    PipelineStatus.DIFFICULTY_ESTIMATED,
    PipelineStatus.REVIEW_PASSED,
    PipelineStatus.PUBLISHED,
)


@dataclass(frozen=True, slots=True)
class ParsedPayload:
    """Structured parse output after Parsing / Normalization."""

    stem: str
    spec: Mapping[str, Any]
    answer: str | None = None
    explanation: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "spec", dict(self.spec))
        if not self.stem.strip():
            raise ContentError("parsed stem must be non-empty")

    def to_dict(self) -> dict[str, Any]:
        return {
            "stem": self.stem,
            "spec": dict(self.spec),
            "answer": self.answer,
            "explanation": self.explanation,
        }


@dataclass(slots=True)
class ContentItem:
    """Ingestion pipeline object (schema §4 content_item)."""

    id: UUID
    source_layer: SourceLayer
    subject: str
    pipeline_status: PipelineStatus
    fingerprint: str
    created_at: datetime
    source_url: str | None = None
    collected_at: datetime | None = None
    raw_refs: Mapping[str, Any] | None = None
    raw_text: str | None = None
    parsed: ParsedPayload | None = None
    l2_id: str | None = None
    l4_id: str | None = None
    incomplete_tag: bool = False
    competency: str | None = None
    skill_ids: tuple[str, ...] = ()
    difficulty_est: float | None = None
    quality_reviewer: str | None = None
    quality_reviewed: bool = False
    site_source_id: UUID | None = None
    last_event_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.created_at.tzinfo is None:
            raise ContentError("created_at must be timezone-aware")
        if self.collected_at is not None and self.collected_at.tzinfo is None:
            raise ContentError("collected_at must be timezone-aware")
        if self.raw_refs is not None:
            self.raw_refs = dict(self.raw_refs)
        self.skill_ids = tuple(self.skill_ids)
        if not self.subject.strip():
            raise ContentError("subject required")
        if not self.fingerprint.strip() and self.pipeline_status not in {
            PipelineStatus.INGESTED,
            PipelineStatus.OCR_DONE,
            PipelineStatus.PARSED,
            PipelineStatus.PENDING_CONTENT_PIPELINE,
        }:
            raise ContentError("fingerprint required after normalization")

    @property
    def is_selectable(self) -> bool:
        return (
            self.pipeline_status == PipelineStatus.PUBLISHED
            and self.quality_reviewed
            and self.l2_id is not None
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "source_layer": self.source_layer.value,
            "source_url": self.source_url,
            "collected_at": (
                self.collected_at.isoformat() if self.collected_at else None
            ),
            "raw_refs": dict(self.raw_refs) if self.raw_refs else None,
            "raw_text": self.raw_text,
            "pipeline_status": self.pipeline_status.value,
            "fingerprint": self.fingerprint,
            "l2_id": self.l2_id,
            "l4_id": self.l4_id,
            "incomplete_tag": self.incomplete_tag,
            "subject": self.subject,
            "competency": self.competency,
            "skill_ids": list(self.skill_ids),
            "difficulty_est": self.difficulty_est,
            "quality_reviewer": self.quality_reviewer,
            "quality_reviewed": self.quality_reviewed,
            "parsed": self.parsed.to_dict() if self.parsed else None,
            "site_source_id": str(self.site_source_id) if self.site_source_id else None,
            "created_at": self.created_at.isoformat(),
            "last_event_id": str(self.last_event_id) if self.last_event_id else None,
        }


@dataclass(frozen=True, slots=True)
class QuestionProjection:
    """Selectable question projection (schema §4 question). Only after publish."""

    id: UUID
    content_item_id: UUID
    stem: str
    spec: Mapping[str, Any]
    competency: str
    knowledge_point_ids: tuple[str, ...]
    skill_ids: tuple[str, ...]
    status: str = "published"

    def __post_init__(self) -> None:
        object.__setattr__(self, "spec", dict(self.spec))
        object.__setattr__(self, "knowledge_point_ids", tuple(self.knowledge_point_ids))
        object.__setattr__(self, "skill_ids", tuple(self.skill_ids))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "content_item_id": str(self.content_item_id),
            "stem": self.stem,
            "spec": dict(self.spec),
            "competency": self.competency,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "skill_ids": list(self.skill_ids),
            "status": self.status,
        }


@dataclass
class ContentItemStore:
    """In-memory content_item + fingerprint index (UNIQUE fingerprint for published)."""

    _by_id: dict[UUID, ContentItem] = field(default_factory=dict)
    _published_by_fingerprint: dict[str, UUID] = field(default_factory=dict)
    _questions: dict[UUID, QuestionProjection] = field(default_factory=dict)

    def add(self, item: ContentItem) -> None:
        if item.id in self._by_id:
            raise ContentError(f"duplicate content_item id {item.id}")
        self._by_id[item.id] = item

    def get(self, item_id: UUID) -> ContentItem | None:
        return self._by_id.get(item_id)

    def require(self, item_id: UUID) -> ContentItem:
        item = self.get(item_id)
        if item is None:
            raise ContentError(f"unknown content_item {item_id}")
        return item

    def all_items(self) -> tuple[ContentItem, ...]:
        return tuple(self._by_id.values())

    def published_fingerprint_owner(self, fingerprint: str) -> UUID | None:
        return self._published_by_fingerprint.get(fingerprint)

    def register_published(self, item: ContentItem, question: QuestionProjection) -> None:
        if item.pipeline_status != PipelineStatus.PUBLISHED:
            raise ContentError("register_published requires published status")
        existing = self._published_by_fingerprint.get(item.fingerprint)
        if existing is not None and existing != item.id:
            raise ContentError(
                f"fingerprint {item.fingerprint!r} already published as {existing}"
            )
        self._published_by_fingerprint[item.fingerprint] = item.id
        self._by_id[item.id] = item
        self._questions[question.id] = question

    def questions_published(self) -> tuple[QuestionProjection, ...]:
        return tuple(q for q in self._questions.values() if q.status == "published")

    def get_question(self, question_id: UUID) -> QuestionProjection | None:
        return self._questions.get(question_id)


def new_content_item_id() -> UUID:
    return uuid4()


def new_question_id() -> UUID:
    return uuid4()


def utc_now() -> datetime:
    return datetime.now(UTC)
