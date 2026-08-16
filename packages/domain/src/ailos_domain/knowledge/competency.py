"""mastery_competency — per-(student, KP, bloom) Bloom vector (DATABASE_SCHEMA §5).

Forbidden: collapsing Bloom into a single mastery column. Write/update from Evidence
belongs to later TPs; this module is model + read helpers only (TP-05).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from ailos_domain.knowledge.grain import mastery_attachment_grain
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.skill import BLOOM_RANK, CANONICAL_BLOOM_LEVELS


# Portrait "verified" floor — below this the level is not treated as demonstrated.
DEFAULT_VERIFIED_THRESHOLD = 0.5


@dataclass(frozen=True, slots=True)
class MasteryCompetency:
    """One Bloom axis value for a student×knowledge_point. Independent of other blooms."""

    student_id: str
    knowledge_point_id: str
    bloom_level: str
    value: float

    def __post_init__(self) -> None:
        if self.bloom_level not in CANONICAL_BLOOM_LEVELS:
            raise ValueError(
                f"unknown bloom_level {self.bloom_level!r}; "
                f"canonical={sorted(CANONICAL_BLOOM_LEVELS)}"
            )
        if not (0.0 <= self.value <= 1.0):
            raise ValueError("value must be in [0, 1]")
        if not self.student_id or not self.knowledge_point_id:
            raise ValueError("student_id and knowledge_point_id must be non-empty")

    def to_dict(self) -> dict[str, object]:
        """Shape matches contracts MasteryCompetency / DATABASE_SCHEMA §5."""
        return {
            "student_id": self.student_id,
            "knowledge_point_id": self.knowledge_point_id,
            "bloom_level": self.bloom_level,
            "value": self.value,
        }


class CompetencyStoreError(ValueError):
    """Invalid competency vector mutation or lookup."""


@dataclass
class CompetencyStore:
    """Bloom vector store keyed by (student_id, knowledge_point_id, bloom_level).

    No single ``mastery`` aggregate is stored or derived as write truth.
    """

    _rows: dict[tuple[str, str, str], MasteryCompetency] = field(default_factory=dict)

    def upsert(self, row: MasteryCompetency) -> None:
        key = (row.student_id, row.knowledge_point_id, row.bloom_level)
        self._rows[key] = row

    def get(
        self,
        student_id: str | UUID,
        knowledge_point_id: str,
        bloom_level: str,
    ) -> MasteryCompetency | None:
        sid = str(student_id)
        return self._rows.get((sid, knowledge_point_id, bloom_level))

    def require(
        self,
        student_id: str | UUID,
        knowledge_point_id: str,
        bloom_level: str,
    ) -> MasteryCompetency:
        row = self.get(student_id, knowledge_point_id, bloom_level)
        if row is None:
            raise CompetencyStoreError(
                f"missing competency "
                f"({student_id!s}, {knowledge_point_id!r}, {bloom_level!r})"
            )
        return row

    def for_kp(
        self, student_id: str | UUID, knowledge_point_id: str
    ) -> tuple[MasteryCompetency, ...]:
        sid = str(student_id)
        rows = [
            r
            for (s, kp, _), r in self._rows.items()
            if s == sid and kp == knowledge_point_id
        ]
        return tuple(sorted(rows, key=lambda r: BLOOM_RANK[r.bloom_level]))

    def all_rows(self) -> tuple[MasteryCompetency, ...]:
        return tuple(
            sorted(
                self._rows.values(),
                key=lambda r: (r.student_id, r.knowledge_point_id, BLOOM_RANK[r.bloom_level]),
            )
        )

    def as_dicts(self) -> list[dict[str, object]]:
        return [r.to_dict() for r in self.all_rows()]

    def vector_dict(
        self, student_id: str | UUID, knowledge_point_id: str
    ) -> dict[str, float]:
        """Independent bloom → value map (no collapsed mastery scalar)."""
        return {r.bloom_level: r.value for r in self.for_kp(student_id, knowledge_point_id)}


def verified_highest_bloom(
    store: CompetencyStore,
    student_id: str | UUID,
    knowledge_point_id: str,
    *,
    threshold: float = DEFAULT_VERIFIED_THRESHOLD,
) -> str | None:
    """Highest Bloom with value ≥ threshold — read model for portrait green-ramp."""
    best: str | None = None
    best_rank = 0
    for row in store.for_kp(student_id, knowledge_point_id):
        if row.value < threshold:
            continue
        rank = BLOOM_RANK[row.bloom_level]
        if rank > best_rank:
            best_rank = rank
            best = row.bloom_level
    return best


def competency_attachment_grain(
    graph: KnowledgeGraph, knowledge_point_id: str
) -> str:
    """Grain for competency rows: reuse TP-04 grain.py; Bloom must not alter it."""
    return mastery_attachment_grain(graph, knowledge_point_id)
