"""Item Selector — only published + quality-reviewed items (CONTENT_ENGINE §2/§6)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from ailos_domain.content.errors import SelectionRejected
from ailos_domain.content.models import ContentItemStore, QuestionProjection


@dataclass
class ItemSelector:
    """Selects from published bank only — unreviewed items are invisible."""

    store: ContentItemStore

    def select(
        self,
        *,
        knowledge_point_ids: Sequence[str],
        competency: str | None = None,
        exclude_question_ids: Sequence[UUID] | None = None,
    ) -> QuestionProjection | None:
        """Pick first published match. ``exclude_question_ids`` skips originals (variants)."""
        wanted = set(knowledge_point_ids)
        if not wanted:
            return None
        excluded = {UUID(str(x)) for x in (exclude_question_ids or ())}
        for q in sorted(self.store.questions_published(), key=lambda x: str(x.id)):
            if q.id in excluded:
                continue
            item = self.store.get(q.content_item_id)
            if item is None or not item.is_selectable:
                continue
            if not wanted.intersection(q.knowledge_point_ids):
                continue
            if competency is not None and q.competency != competency:
                continue
            return q
        return None

    def require_selectable(self, question_id: UUID) -> QuestionProjection:
        q = self.store.get_question(question_id)
        if q is None:
            raise SelectionRejected(f"unknown question {question_id}")
        item = self.store.get(q.content_item_id)
        if item is None or not item.is_selectable:
            raise SelectionRejected(
                "question not selectable: unpublished or QA review incomplete"
            )
        if q.status != "published":
            raise SelectionRejected(f"question status={q.status!r} not published")
        return q

    def assert_not_selectable_unless_reviewed(self, content_item_id: UUID) -> None:
        """AC helper: unreviewed items must raise if forced into selection path."""
        item = self.store.require(content_item_id)
        if not item.is_selectable:
            raise SelectionRejected(
                f"content_item {content_item_id} not reviewed/published"
            )
