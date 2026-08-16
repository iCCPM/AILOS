"""Variant selection for Mistake — same published bank as Examiner (TP-22).

Priority (MISTAKE_ENGINE §4):
  1. Content Engine published Question (same L4 / competency)
  2. Examiner/Generating draft via TP-18 propose → ParkContentDraft commit
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.ai.models import ContentDraftPlaceholder
from ailos_domain.ai.orchestrator import AIOrchestrator
from ailos_domain.content.models import QuestionProjection
from ailos_domain.content.selector import ItemSelector
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.mistake.errors import MistakeError
from ailos_domain.mistake.models import Mistake
from ailos_domain.tutor.examiner import ExaminerService


@dataclass(frozen=True, slots=True)
class VariantSelection:
    """Outcome of scheduling a variant for a Classified/Recurring mistake."""

    source: str  # "bank" | "ai_draft"
    question: QuestionProjection | None
    draft: ContentDraftPlaceholder | None
    events: tuple[EventEnvelope, ...]
    rejected: bool = False
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "question": self.question.to_dict() if self.question else None,
            "draft": self.draft.to_dict() if self.draft else None,
            "rejected": self.rejected,
            "reason": self.reason,
            "published": self.source == "bank",
        }


def select_variant_for_mistake(
    *,
    mistake: Mistake,
    selector: ItemSelector,
    orch: AIOrchestrator | None = None,
    competency: str | None = None,
    exclude_question_ids: Sequence[UUID] | None = None,
    occurred_at: datetime | None = None,
    commit_ai_draft: bool = True,
) -> VariantSelection:
    """Shared selection path with Examiner — published QuestionProjection only."""
    if not mistake.kp_ids:
        raise MistakeError("variant selection requires KP binding")
    comp = competency or mistake.competency or "apply"
    # Prefer L4 ids when present; selector matches any intersection.
    published = selector.select(
        knowledge_point_ids=list(mistake.kp_ids),
        competency=comp,
        exclude_question_ids=exclude_question_ids,
    )
    if published is not None:
        return VariantSelection(
            source="bank",
            question=published,
            draft=None,
            events=(),
        )

    if orch is None:
        return VariantSelection(
            source="ai_draft",
            question=None,
            draft=None,
            events=(),
            rejected=True,
            reason="no_published_match_and_no_orchestrator",
        )

    examiner = ExaminerService(orch=orch, selector=selector)
    result = examiner.select_or_draft(
        student_id=mistake.student_id,
        knowledge_point_ids=list(mistake.kp_ids),
        competency=comp,
        occurred_at=occurred_at,
        commit_ai_draft=commit_ai_draft,
        exclude_question_ids=exclude_question_ids,
    )
    return VariantSelection(
        source=result.source,
        question=result.question,
        draft=result.draft,
        events=result.events,
        rejected=result.rejected,
        reason=result.reason,
    )
