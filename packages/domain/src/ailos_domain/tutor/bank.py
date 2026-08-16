"""Published question bank — DATABASE_SCHEMA §4 question projection (TP-19).

Examiner must prefer ``status=published`` items before AI Generating drafts.
Auto-ingest / publish of AI drafts is TP-21 — this bank is never mutated by Generating.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.tutor.errors import QuestionBankError

QUESTION_STATUS_PUBLISHED = "published"


@dataclass(frozen=True, slots=True)
class PublishedQuestion:
    """Selectable question projection (schema §4). Only published rows are selectable."""

    id: UUID
    content_item_id: UUID
    stem: str
    spec: Mapping[str, Any]
    competency: str
    knowledge_point_ids: tuple[str, ...]
    skill_ids: tuple[str, ...]
    status: str = QUESTION_STATUS_PUBLISHED

    def __post_init__(self) -> None:
        object.__setattr__(self, "spec", dict(self.spec))
        object.__setattr__(self, "knowledge_point_ids", tuple(self.knowledge_point_ids))
        object.__setattr__(self, "skill_ids", tuple(self.skill_ids))
        if self.status != QUESTION_STATUS_PUBLISHED:
            raise QuestionBankError(
                f"bank may only hold published questions; got status={self.status!r}"
            )
        if not self.stem.strip():
            raise QuestionBankError("stem must be non-empty")
        if not self.knowledge_point_ids:
            raise QuestionBankError("knowledge_point_ids must be non-empty")
        if not self.competency.strip():
            raise QuestionBankError("competency must be non-empty")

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
class PublishedQuestionBank:
    """In-memory published catalog. Generating drafts never call ``add``."""

    _by_id: dict[UUID, PublishedQuestion] = field(default_factory=dict)

    def add(self, question: PublishedQuestion) -> None:
        if question.id in self._by_id:
            raise QuestionBankError(f"duplicate question id {question.id}")
        if question.status != QUESTION_STATUS_PUBLISHED:
            raise QuestionBankError("only published questions may enter the bank")
        self._by_id[question.id] = question

    def get(self, question_id: UUID) -> PublishedQuestion | None:
        return self._by_id.get(question_id)

    def all_published(self) -> tuple[PublishedQuestion, ...]:
        return tuple(self._by_id.values())

    def find_published(
        self,
        *,
        knowledge_point_ids: Sequence[str],
        competency: str | None = None,
    ) -> PublishedQuestion | None:
        """Prefer bank hit over AI draft (AI_ARCHITECTURE §2.3)."""
        wanted = set(knowledge_point_ids)
        if not wanted:
            return None
        for q in sorted(self._by_id.values(), key=lambda x: str(x.id)):
            if not wanted.intersection(q.knowledge_point_ids):
                continue
            if competency is not None and q.competency != competency:
                continue
            return q
        return None


def load_phase1_question_bank() -> PublishedQuestionBank:
    """Minimal published fixture for ALG-QUAD L4 (Examiner bank-first tests)."""
    bank = PublishedQuestionBank()
    bank.add(
        PublishedQuestion(
            id=UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaa0001"),
            content_item_id=UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbb0001"),
            stem="一元二次方程 x² − 5x + 6 = 0 的两根之和是多少？",
            spec={
                "kind": "multiple_choice",
                "options": {"A": "5", "B": "6", "C": "-5", "D": "1"},
                "answer": "A",
            },
            competency="apply",
            knowledge_point_ids=("ALG-QUAD-L4-vieta",),
            skill_ids=("bloom-apply",),
        )
    )
    bank.add(
        PublishedQuestion(
            id=UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaa0002"),
            content_item_id=UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbb0002"),
            stem="用求根公式解 x² − 2x − 3 = 0，写出两根。",
            spec={
                "kind": "fill_blank",
                "accepted": ["3,-1", "-1,3", "x=3或x=-1"],
            },
            competency="apply",
            knowledge_point_ids=("ALG-QUAD-L4-formula",),
            skill_ids=("bloom-apply",),
        )
    )
    return bank


def new_question_id() -> UUID:
    return uuid4()
