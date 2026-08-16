"""Skill and KnowledgePointSkill matrix — independent Bloom dimension (T-C1 / DOMAIN §2.4b).

Bloom is NOT a KnowledgePoint subtree. Same Skill may hang on many KPs; same KP may
link many Skills. Tree-shaped Bloom children would duplicate nodes and break reuse.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum


class BloomLevel(StrEnum):
    """DATABASE_SCHEMA skill.bloom_level — six independent competency axes."""

    RECALL = "recall"
    UNDERSTAND = "understand"
    APPLY = "apply"
    ANALYZE = "analyze"
    EVALUATE = "evaluate"
    CREATE = "create"


CANONICAL_BLOOM_LEVELS: frozenset[str] = frozenset(b.value for b in BloomLevel)

BLOOM_RANK: dict[str, int] = {
    BloomLevel.RECALL.value: 1,
    BloomLevel.UNDERSTAND.value: 2,
    BloomLevel.APPLY.value: 3,
    BloomLevel.ANALYZE.value: 4,
    BloomLevel.EVALUATE.value: 5,
    BloomLevel.CREATE.value: 6,
}


@dataclass(frozen=True, slots=True)
class Skill:
    """Ability axis (Bloom or subject-specific). Not a knowledge node."""

    skill_id: str
    bloom_level: str
    description: str
    subject: str | None = None

    def __post_init__(self) -> None:
        if self.bloom_level not in CANONICAL_BLOOM_LEVELS:
            raise ValueError(
                f"unknown bloom_level {self.bloom_level!r}; "
                f"canonical={sorted(CANONICAL_BLOOM_LEVELS)}"
            )
        if not self.skill_id:
            raise ValueError("skill_id must be non-empty")

    def to_dict(self) -> dict[str, object]:
        """Shape matches contracts Skill / DATABASE_SCHEMA §3."""
        return {
            "skill_id": self.skill_id,
            "bloom_level": self.bloom_level,
            "description": self.description,
            "subject": self.subject,
        }


@dataclass(frozen=True, slots=True)
class KnowledgePointSkill:
    """Matrix link PK (knowledge_point_id, skill_id) — not a tree edge."""

    knowledge_point_id: str
    skill_id: str

    def __post_init__(self) -> None:
        if not self.knowledge_point_id or not self.skill_id:
            raise ValueError("knowledge_point_id and skill_id must be non-empty")

    def to_dict(self) -> dict[str, object]:
        return {
            "knowledge_point_id": self.knowledge_point_id,
            "skill_id": self.skill_id,
        }


class SkillMatrixError(ValueError):
    """Invalid skill catalog or matrix mutation."""


@dataclass
class SkillMatrix:
    """In-memory skill catalog + KP×Skill association matrix."""

    _skills: dict[str, Skill] = field(default_factory=dict)
    _links: list[KnowledgePointSkill] = field(default_factory=list)
    _link_keys: set[tuple[str, str]] = field(default_factory=set)

    def add_skill(self, skill: Skill) -> None:
        if skill.skill_id in self._skills:
            raise SkillMatrixError(f"duplicate skill_id {skill.skill_id!r}")
        self._skills[skill.skill_id] = skill

    def link(self, association: KnowledgePointSkill) -> None:
        key = (association.knowledge_point_id, association.skill_id)
        if key in self._link_keys:
            raise SkillMatrixError(f"duplicate matrix link {key}")
        if association.skill_id not in self._skills:
            raise SkillMatrixError(f"unknown skill_id {association.skill_id!r}")
        self._links.append(association)
        self._link_keys.add(key)

    def get_skill(self, skill_id: str) -> Skill | None:
        return self._skills.get(skill_id)

    def require_skill(self, skill_id: str) -> Skill:
        skill = self.get_skill(skill_id)
        if skill is None:
            raise SkillMatrixError(f"unknown skill_id {skill_id!r}")
        return skill

    def skills(self) -> tuple[Skill, ...]:
        return tuple(sorted(self._skills.values(), key=lambda s: s.skill_id))

    def links(self) -> tuple[KnowledgePointSkill, ...]:
        return tuple(
            sorted(self._links, key=lambda a: (a.knowledge_point_id, a.skill_id))
        )

    def skills_for_kp(self, knowledge_point_id: str) -> tuple[Skill, ...]:
        ids = [
            a.skill_id
            for a in self._links
            if a.knowledge_point_id == knowledge_point_id
        ]
        return tuple(self._skills[sid] for sid in sorted(ids))

    def kps_for_skill(self, skill_id: str) -> tuple[str, ...]:
        return tuple(
            sorted(
                a.knowledge_point_id
                for a in self._links
                if a.skill_id == skill_id
            )
        )

    def bloom_levels_for_kp(self, knowledge_point_id: str) -> frozenset[str]:
        return frozenset(s.bloom_level for s in self.skills_for_kp(knowledge_point_id))

    def is_matrix_not_tree(self) -> bool:
        """True when at least one skill hangs on ≥2 KPs and one KP has ≥2 skills."""
        skill_fanout = any(len(self.kps_for_skill(s.skill_id)) >= 2 for s in self.skills())
        kp_counts = Counter(a.knowledge_point_id for a in self._links)
        kp_fanout = any(c >= 2 for c in kp_counts.values())
        return skill_fanout and kp_fanout

    def skills_as_dicts(self) -> list[dict[str, object]]:
        return [s.to_dict() for s in self.skills()]

    def links_as_dicts(self) -> list[dict[str, object]]:
        return [a.to_dict() for a in self.links()]
