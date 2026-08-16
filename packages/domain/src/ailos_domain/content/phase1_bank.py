"""Phase-1 published Question fixtures for Examiner + Mistake variants (TP-22).

Authority: Content Engine ``QuestionProjection`` is the sole selectable read model.
Former Examiner-side ``PublishedQuestionBank`` is abolished — seed here instead.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from ailos_domain.content.fingerprint import stem_fingerprint
from ailos_domain.content.models import (
    ContentItem,
    ContentItemStore,
    ParsedPayload,
    PipelineStatus,
    QuestionProjection,
    SourceLayer,
)
from ailos_domain.subjects import Subject

# Stable IDs — same stems as the retired tutor bank fixtures.
_Q_VIETA = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaa0001")
_ITEM_VIETA = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbb0001")
_Q_FORMULA = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaa0002")
_ITEM_FORMULA = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbb0002")

_STEM_VIETA = "一元二次方程 x² − 5x + 6 = 0 的两根之和是多少？"
_STEM_FORMULA = "用求根公式解 x² − 2x − 3 = 0，写出两根。"


def seed_phase1_published_questions(store: ContentItemStore) -> ContentItemStore:
    """Idempotently register Phase-1 published questions into a Content store."""
    existing = {q.id for q in store.questions_published()}
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)

    if _Q_VIETA not in existing:
        item = ContentItem(
            id=_ITEM_VIETA,
            source_layer=SourceLayer.OFFICIAL,
            subject=Subject.MATHEMATICS.value,
            pipeline_status=PipelineStatus.PUBLISHED,
            fingerprint=stem_fingerprint(_STEM_VIETA),
            created_at=now,
            parsed=ParsedPayload(
                stem=_STEM_VIETA,
                spec={
                    "kind": "multiple_choice",
                    "options": {"A": "5", "B": "6", "C": "-5", "D": "1"},
                    "answer": "A",
                },
                answer="A",
            ),
            l2_id="ALG-QUAD",
            l4_id="ALG-QUAD-L4-vieta",
            incomplete_tag=False,
            competency="apply",
            skill_ids=("bloom-apply",),
            quality_reviewed=True,
            quality_reviewer="phase1-fixture",
        )
        question = QuestionProjection(
            id=_Q_VIETA,
            content_item_id=_ITEM_VIETA,
            stem=_STEM_VIETA,
            spec=dict(item.parsed.spec),
            competency="apply",
            knowledge_point_ids=("ALG-QUAD", "ALG-QUAD-L4-vieta"),
            skill_ids=("bloom-apply",),
            status="published",
        )
        store.register_published(item, question)

    if _Q_FORMULA not in existing:
        item = ContentItem(
            id=_ITEM_FORMULA,
            source_layer=SourceLayer.OFFICIAL,
            subject=Subject.MATHEMATICS.value,
            pipeline_status=PipelineStatus.PUBLISHED,
            fingerprint=stem_fingerprint(_STEM_FORMULA),
            created_at=now,
            parsed=ParsedPayload(
                stem=_STEM_FORMULA,
                spec={
                    "kind": "fill_blank",
                    "accepted": ["3,-1", "-1,3", "x=3或x=-1"],
                },
                answer="3,-1",
            ),
            l2_id="ALG-QUAD",
            l4_id="ALG-QUAD-L4-formula",
            incomplete_tag=False,
            competency="apply",
            skill_ids=("bloom-apply",),
            quality_reviewed=True,
            quality_reviewer="phase1-fixture",
        )
        question = QuestionProjection(
            id=_Q_FORMULA,
            content_item_id=_ITEM_FORMULA,
            stem=_STEM_FORMULA,
            spec=dict(item.parsed.spec),
            competency="apply",
            knowledge_point_ids=("ALG-QUAD", "ALG-QUAD-L4-formula"),
            skill_ids=("bloom-apply",),
            status="published",
        )
        store.register_published(item, question)

    return store


def new_phase1_content_store() -> ContentItemStore:
    """Fresh store with Phase-1 published fixtures (Examiner / variant tests)."""
    return seed_phase1_published_questions(ContentItemStore())
