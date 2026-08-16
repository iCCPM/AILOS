"""KnowledgePoint / KnowledgeEdge — field names align with DATABASE_SCHEMA §2
and packages/contracts KnowledgePoint / KnowledgeEdge.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class EdgeType(StrEnum):
    """Constitution 7 edge types (T-G1 / DOMAIN §2.5). CrossSubject is architecture-only."""

    PREREQUISITE = "Prerequisite"
    SUCCESSOR = "Successor"
    RELATED = "Related"
    CONTAINS = "Contains"
    TRANSFER = "Transfer"
    EQUIVALENT = "Equivalent"
    DERIVED = "Derived"


CANONICAL_EDGE_TYPES: frozenset[str] = frozenset(e.value for e in EdgeType)


class KnowledgePointStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"


@dataclass(frozen=True, slots=True)
class KnowledgePoint:
    """Graph node L1–L4. Tree parent_id is convenience only; edges are authoritative."""

    id: str
    subject: str
    stage: str
    level: int
    parent_id: str | None
    name: str
    description: str
    grade: str
    difficulty: float
    importance: float
    estimated_learning_time_min: int
    exam_weight: float | None
    content_pack: str | None
    status: str
    bnup_ref: dict[str, Any] | None
    curriculum_ref: str | None

    def __post_init__(self) -> None:
        if self.level not in (1, 2, 3, 4):
            raise ValueError(f"level must be 1–4, got {self.level}")
        if not (0.0 <= self.difficulty <= 1.0):
            raise ValueError("difficulty must be in [0, 1]")
        if not (0.0 <= self.importance <= 1.0):
            raise ValueError("importance must be in [0, 1]")

    def to_dict(self) -> dict[str, object]:
        """Shape matches contracts KnowledgePoint / KNOWLEDGE_POINT_FIELDS."""
        return {
            "id": self.id,
            "subject": self.subject,
            "stage": self.stage,
            "level": self.level,
            "parent_id": self.parent_id,
            "name": self.name,
            "description": self.description,
            "grade": self.grade,
            "difficulty": self.difficulty,
            "importance": self.importance,
            "estimated_learning_time_min": self.estimated_learning_time_min,
            "exam_weight": self.exam_weight,
            "content_pack": self.content_pack,
            "status": self.status,
            "bnup_ref": self.bnup_ref,
            "curriculum_ref": self.curriculum_ref,
        }


@dataclass(frozen=True, slots=True)
class KnowledgeEdge:
    """Directed labeled edge. UNIQUE(from_id, to_id, type)."""

    from_id: str
    to_id: str
    type: str

    def __post_init__(self) -> None:
        if self.type not in CANONICAL_EDGE_TYPES:
            raise ValueError(
                f"unknown edge type {self.type!r}; "
                f"canonical={sorted(CANONICAL_EDGE_TYPES)}"
            )
        if self.from_id == self.to_id:
            raise ValueError("self-loop edges are forbidden")

    def to_dict(self) -> dict[str, object]:
        """Shape matches contracts KnowledgeEdge / KNOWLEDGE_EDGE_FIELDS."""
        return {
            "from_id": self.from_id,
            "to_id": self.to_id,
            "type": self.type,
        }
