"""Unified content pipeline — nine steps (CONTENT_ENGINE §2).

Order is fixed:
Ingestion → OCR → Parsing → Normalization → Knowledge Tagging →
Deduplication → Difficulty Estimation → Quality Review → (publish) →
Item Selection (separate).

AI Generating drafts enter only via ParkContentDraft → pending_content_pipeline;
never auto-published.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.content.errors import (
    DuplicateFingerprintError,
    PipelineError,
)
from ailos_domain.content.fingerprint import stem_fingerprint
from ailos_domain.content.models import (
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
from ailos_domain.content.qa import assert_review_passed, review_content_item
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.knowledge.grain import has_l4_descendant
from ailos_domain.knowledge.graph import KnowledgeGraph

EVENT_CONTENT_PUBLISHED = "ContentPublished"


@dataclass(frozen=True, slots=True)
class TaggingInput:
    l2_id: str
    l4_id: str | None = None
    incomplete_tag: bool = False
    competency: str = "apply"
    skill_ids: tuple[str, ...] = ("bloom-apply",)


@dataclass
class ContentPipeline:
    """Deterministic Ingestion→…→Publish pipeline + event append."""

    store: ContentItemStore
    graph: KnowledgeGraph
    event_store: EventStore | None = None
    # Optional OCR stub results keyed by image_ref
    ocr_texts: dict[str, str] = field(default_factory=dict)

    # --- ingestion entry points -------------------------------------------------

    def ingest_text(
        self,
        *,
        text: str,
        source_layer: SourceLayer,
        subject: str,
        source_url: str | None = None,
        collected_at: datetime | None = None,
        site_source_id: UUID | None = None,
        raw_refs: Mapping[str, Any] | None = None,
        created_at: datetime | None = None,
    ) -> ContentItem:
        now = created_at or utc_now()
        item = ContentItem(
            id=new_content_item_id(),
            source_layer=source_layer,
            subject=subject,
            pipeline_status=PipelineStatus.INGESTED,
            fingerprint="",  # filled at Normalization
            created_at=now,
            source_url=source_url,
            collected_at=collected_at or (now if source_url else None),
            raw_refs=dict(raw_refs) if raw_refs else None,
            raw_text=text,
            site_source_id=site_source_id,
        )
        self.store.add(item)
        return item

    def park_ai_draft(
        self,
        *,
        content_body: str,
        subject: str,
        knowledge_point_ids: Sequence[str],
        competency: str = "apply",
        created_at: datetime | None = None,
    ) -> ContentItem:
        """ParkContentDraft path — pending_content_pipeline; never published here."""
        now = created_at or utc_now()
        item = ContentItem(
            id=new_content_item_id(),
            source_layer=SourceLayer.AI,
            subject=subject,
            pipeline_status=PipelineStatus.PENDING_CONTENT_PIPELINE,
            fingerprint="",
            created_at=now,
            raw_text=content_body,
            competency=competency,
            l4_id=knowledge_point_ids[0] if knowledge_point_ids else None,
            incomplete_tag=True,
            skill_ids=("bloom-apply",),
        )
        self.store.add(item)
        return item

    def accept_parked_draft(self, item_id: UUID) -> ContentItem:
        """Move parked AI draft into Ingested so the nine-step pipeline can run."""
        item = self.store.require(item_id)
        if item.pipeline_status != PipelineStatus.PENDING_CONTENT_PIPELINE:
            raise PipelineError(
                f"accept_parked_draft requires pending_content_pipeline; "
                f"got {item.pipeline_status.value}"
            )
        if item.source_layer != SourceLayer.AI:
            raise PipelineError("accept_parked_draft only for ai layer")
        item.pipeline_status = PipelineStatus.INGESTED
        return item

    # --- pipeline steps ---------------------------------------------------------

    def run_ocr(self, item_id: UUID) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.INGESTED)
        refs = item.raw_refs or {}
        image_ref = refs.get("image_ref") or refs.get("pdf_ref")
        if image_ref:
            text = self.ocr_texts.get(str(image_ref))
            if text is None:
                raise PipelineError(f"OCR stub missing for {image_ref!r}")
            item.raw_text = (item.raw_text or "") + text
        # pure text: skip OCR work but advance
        item.pipeline_status = PipelineStatus.OCR_DONE
        return item

    def run_parsing(self, item_id: UUID) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.OCR_DONE)
        text = (item.raw_text or "").strip()
        if not text:
            raise PipelineError("raw_text empty at Parsing")
        stem, spec, answer, explanation = _parse_simple(text)
        item.parsed = ParsedPayload(
            stem=stem, spec=spec, answer=answer, explanation=explanation
        )
        item.pipeline_status = PipelineStatus.PARSED
        return item

    def run_normalization(self, item_id: UUID) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.PARSED)
        if item.parsed is None:
            raise PipelineError("parsed payload missing")
        stem = _normalize_latexish(item.parsed.stem)
        spec = dict(item.parsed.spec)
        item.parsed = ParsedPayload(
            stem=stem,
            spec=spec,
            answer=item.parsed.answer,
            explanation=item.parsed.explanation,
        )
        item.fingerprint = stem_fingerprint(stem)
        item.pipeline_status = PipelineStatus.NORMALIZED
        return item

    def run_tagging(self, item_id: UUID, tagging: TaggingInput) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.NORMALIZED)
        l2 = self.graph.get_node(tagging.l2_id)
        if l2 is None or l2.level != 2:
            raise PipelineError(f"tagging requires published L2; got {tagging.l2_id!r}")
        if tagging.l4_id:
            l4 = self.graph.get_node(tagging.l4_id)
            if l4 is None or l4.level != 4:
                raise PipelineError(
                    f"tagging L4 must be published level-4; got {tagging.l4_id!r}"
                )
            item.l4_id = tagging.l4_id
            item.incomplete_tag = False
        else:
            item.l4_id = None
            if not tagging.incomplete_tag:
                raise PipelineError("L4 absent requires explicit incomplete_tag")
            if has_l4_descendant(self.graph, tagging.l2_id):
                raise PipelineError(
                    f"L2 {tagging.l2_id!r} has published L4 descendants; "
                    "l4_id required (CONTENT_ENGINE §6 tightened 2026-08-17)"
                )
            item.incomplete_tag = True
        item.l2_id = tagging.l2_id
        item.competency = tagging.competency
        item.skill_ids = tuple(tagging.skill_ids)
        item.pipeline_status = PipelineStatus.TAGGED
        return item

    def run_deduplication(self, item_id: UUID) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.TAGGED)
        if not item.fingerprint:
            raise PipelineError("fingerprint required before dedup")
        owner = self.store.published_fingerprint_owner(item.fingerprint)
        if owner is not None and owner != item.id:
            item.pipeline_status = PipelineStatus.DUPLICATE_REJECTED
            return item
        item.pipeline_status = PipelineStatus.DEDUPED
        return item

    def run_difficulty_estimation(self, item_id: UUID) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.DEDUPED)
        # Rule-based initial estimate (IRT [仅架构占位]).
        stem_len = len(item.parsed.stem) if item.parsed else 0
        item.difficulty_est = min(1.0, 0.2 + stem_len / 500.0)
        item.pipeline_status = PipelineStatus.DIFFICULTY_ESTIMATED
        return item

    def run_quality_review(
        self, item_id: UUID, *, reviewer: str = "qa-rules:v1"
    ) -> ContentItem:
        item = self.store.require(item_id)
        self._require_status(item, PipelineStatus.DIFFICULTY_ESTIMATED)
        result = review_content_item(item, self.graph, reviewer=reviewer)
        item.quality_reviewer = result.reviewer
        if result.passed:
            item.quality_reviewed = True
            item.pipeline_status = PipelineStatus.REVIEW_PASSED
        else:
            item.quality_reviewed = False
            item.pipeline_status = PipelineStatus.REVIEW_FAILED
        return item

    def publish(self, item_id: UUID, *, occurred_at: datetime | None = None) -> (
        tuple[ContentItem, QuestionProjection]
    ):
        """Promote review_passed → published + Question projection + event."""
        item = self.store.require(item_id)
        if item.pipeline_status == PipelineStatus.DUPLICATE_REJECTED:
            raise DuplicateFingerprintError(
                f"fingerprint {item.fingerprint!r} already published"
            )
        self._require_status(item, PipelineStatus.REVIEW_PASSED)
        if not item.quality_reviewed:
            raise PipelineError("quality_reviewed required before publish")
        if not item.l2_id:
            raise PipelineError("l2_id required before publish")
        if item.parsed is None:
            raise PipelineError("parsed required before publish")

        owner = self.store.published_fingerprint_owner(item.fingerprint)
        if owner is not None and owner != item.id:
            item.pipeline_status = PipelineStatus.DUPLICATE_REJECTED
            raise DuplicateFingerprintError(
                f"fingerprint {item.fingerprint!r} already published as {owner}"
            )

        kp_ids: list[str] = [item.l2_id]
        if item.l4_id:
            kp_ids.append(item.l4_id)

        question = QuestionProjection(
            id=new_question_id(),
            content_item_id=item.id,
            stem=item.parsed.stem,
            spec=item.parsed.spec,
            competency=item.competency or "apply",
            knowledge_point_ids=tuple(kp_ids),
            skill_ids=item.skill_ids,
            status="published",
        )
        item.pipeline_status = PipelineStatus.PUBLISHED
        event_id = uuid4()
        item.last_event_id = event_id
        self.store.register_published(item, question)

        if self.event_store is not None:
            # Content governance is shared; envelope still requires student_id —
            # use nil UUID as system actor (not a mastery subject).
            system_actor = UUID(int=0)
            evt = EventEnvelope.create(
                event_id=event_id,
                event_type=EVENT_CONTENT_PUBLISHED,
                occurred_at=occurred_at or utc_now(),
                student_id=system_actor,
                producer_context="Content",
                payload={
                    "content_item_id": str(item.id),
                    "question_id": str(question.id),
                    "fingerprint": item.fingerprint,
                    "l2_id": item.l2_id,
                    "l4_id": item.l4_id,
                    "incomplete_tag": item.incomplete_tag,
                    "subject": item.subject,
                    "difficulty_est": item.difficulty_est,
                    "quality_reviewer": item.quality_reviewer,
                    "stem": question.stem,
                    "spec": dict(question.spec),
                    "answer": item.parsed.answer if item.parsed else None,
                    "explanation": (
                        item.parsed.explanation if item.parsed else None
                    ),
                    "competency": question.competency,
                    "knowledge_point_ids": list(question.knowledge_point_ids),
                    "skill_ids": list(question.skill_ids),
                    "source_layer": item.source_layer.value,
                    "source_url": item.source_url,
                },
            )
            self.event_store.append(evt)
        return item, question

    def run_to_publish(
        self,
        item_id: UUID,
        tagging: TaggingInput,
        *,
        reviewer: str = "qa-rules:v1",
    ) -> tuple[ContentItem, QuestionProjection | None]:
        """Run full pipeline from ingested (or advance parked→ingested)."""
        item = self.store.require(item_id)
        if item.pipeline_status == PipelineStatus.PENDING_CONTENT_PIPELINE:
            self.accept_parked_draft(item_id)
        if item.pipeline_status != PipelineStatus.INGESTED:
            raise PipelineError(
                f"run_to_publish starts at ingested; got {item.pipeline_status.value}"
            )
        self.run_ocr(item_id)
        self.run_parsing(item_id)
        self.run_normalization(item_id)
        self.run_tagging(item_id, tagging)
        item = self.run_deduplication(item_id)
        if item.pipeline_status == PipelineStatus.DUPLICATE_REJECTED:
            return item, None
        self.run_difficulty_estimation(item_id)
        item = self.run_quality_review(item_id, reviewer=reviewer)
        if item.pipeline_status != PipelineStatus.REVIEW_PASSED:
            return item, None
        assert_review_passed(
            review_content_item(item, self.graph, reviewer=reviewer)
        )
        return self.publish(item_id)

    @staticmethod
    def _require_status(item: ContentItem, expected: PipelineStatus) -> None:
        if item.pipeline_status != expected:
            raise PipelineError(
                f"expected status {expected.value}, got {item.pipeline_status.value}"
            )


_ANSWER_RE = re.compile(
    r"(?im)^(?:答案|answer)\s*[:：]\s*(.+)$"
)
_EXPLAIN_RE = re.compile(
    r"(?im)^(?:解析|explanation)\s*[:：]\s*(.+)$"
)
_OPTION_RE = re.compile(
    r"(?m)^([A-D])[\.、\)]\s*(.+)$"
)


def _parse_simple(text: str) -> tuple[str, dict[str, Any], str | None, str | None]:
    """Minimal deterministic parser for plain-text / fixture payloads."""
    answer_m = _ANSWER_RE.search(text)
    explain_m = _EXPLAIN_RE.search(text)
    answer = answer_m.group(1).strip() if answer_m else None
    explanation = explain_m.group(1).strip() if explain_m else None

    # Drop matched spans from the end so earlier indices stay valid.
    spans: list[tuple[int, int]] = []
    if answer_m:
        spans.append((answer_m.start(), answer_m.end()))
    if explain_m:
        spans.append((explain_m.start(), explain_m.end()))
    body = text
    for start, end in sorted(spans, reverse=True):
        body = body[:start] + body[end:]

    options = {m.group(1): m.group(2).strip() for m in _OPTION_RE.finditer(body)}
    if options:
        # strip option lines from stem
        stem_lines = []
        for line in body.splitlines():
            if _OPTION_RE.match(line.strip()):
                continue
            stem_lines.append(line)
        stem = "\n".join(stem_lines).strip()
        spec: dict[str, Any] = {
            "kind": "multiple_choice",
            "options": options,
        }
        if answer:
            spec["answer"] = answer
    else:
        stem = body.strip()
        spec = {"kind": "open", "accepted": [answer] if answer else []}

    if not stem:
        stem = text.strip()
    return stem, spec, answer, explanation


def _normalize_latexish(stem: str) -> str:
    """Light normalization: unify ×/x²-ish tokens; collapse whitespace."""
    s = stem.replace("×", "x").replace("−", "-").replace("＝", "=")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()
