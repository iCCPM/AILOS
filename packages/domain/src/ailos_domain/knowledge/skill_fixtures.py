"""Skill matrix + mastery_competency fixtures hung on TP-04 sz_junior_math graph.

Authority: DOMAIN §2.4b / §2.6, DATABASE_SCHEMA §3 / §5 mastery_competency.
Portrait verified_highest_bloom values align with apps/web goal_portrait mock (TP-00D).

Matrix coverage: every L4 (ALG-QUAD §4 + §4b full expansion) links the four core
Bloom skills (recall/understand/apply/analyze); evaluate/create stay unlinked in P1.
ALG-QUAD L4s additionally link the subject skill math-quad-model.
"""

from __future__ import annotations

from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge.competency import CompetencyStore, MasteryCompetency
from ailos_domain.knowledge.fixtures import ALG_QUAD_L4_IDS, EXPANSION_L4_IDS
from ailos_domain.knowledge.skill import (
    BloomLevel,
    KnowledgePointSkill,
    Skill,
    SkillMatrix,
)
from ailos_domain.subjects import Subject

# Generic Bloom skills — reusable across KPs (matrix, not per-node copies).
BLOOM_SKILL_IDS: dict[str, str] = {
    BloomLevel.RECALL.value: "bloom-recall",
    BloomLevel.UNDERSTAND.value: "bloom-understand",
    BloomLevel.APPLY.value: "bloom-apply",
    BloomLevel.ANALYZE.value: "bloom-analyze",
    BloomLevel.EVALUATE.value: "bloom-evaluate",
    BloomLevel.CREATE.value: "bloom-create",
}

_BLOOM_DESCRIPTIONS: dict[str, str] = {
    BloomLevel.RECALL.value: "记忆：再现定义、公式与基本事实",
    BloomLevel.UNDERSTAND.value: "理解：解释概念与方法含义",
    BloomLevel.APPLY.value: "应用：在标准情境中选用方法求解",
    BloomLevel.ANALYZE.value: "分析：拆解条件、比较路径与结构",
    BloomLevel.EVALUATE.value: "评价：评判解法合理性与完备性",
    BloomLevel.CREATE.value: "创造：综合建模或构造新解法",
}

# Bloom levels linked on every L4 (Recall≠Apply independence needs both).
# 典型 Bloom 目标层级见 KG 文档；矩阵挂全下档是因为同一 L4 可在多个层级出题。
_L4_CORE_BLOOMS: tuple[str, ...] = (
    BloomLevel.RECALL.value,
    BloomLevel.UNDERSTAND.value,
    BloomLevel.APPLY.value,
    BloomLevel.ANALYZE.value,
)

# Student A competency fixture — values drive verified_highest_bloom for portrait sync.
# AC case: ALG-QUAD-L4-complete-square has high recall + low apply (legal state).
_STUDENT_A_COMPETENCY: list[tuple[str, str, float]] = [
    # kp_id, bloom, value
    ("ALG-QUAD-L4-concept", BloomLevel.RECALL.value, 0.82),
    ("ALG-QUAD-L4-concept", BloomLevel.UNDERSTAND.value, 0.71),
    ("ALG-QUAD-L4-concept", BloomLevel.APPLY.value, 0.28),
    ("ALG-QUAD-L4-complete-square", BloomLevel.RECALL.value, 0.88),
    ("ALG-QUAD-L4-complete-square", BloomLevel.APPLY.value, 0.18),
    ("ALG-QUAD-L4-formula", BloomLevel.RECALL.value, 0.90),
    ("ALG-QUAD-L4-formula", BloomLevel.UNDERSTAND.value, 0.74),
    ("ALG-QUAD-L4-formula", BloomLevel.APPLY.value, 0.81),
    ("ALG-QUAD-L4-factor", BloomLevel.RECALL.value, 0.76),
    ("ALG-QUAD-L4-factor", BloomLevel.UNDERSTAND.value, 0.63),
    ("ALG-QUAD-L4-factor", BloomLevel.APPLY.value, 0.22),
    ("ALG-QUAD-L4-disc", BloomLevel.RECALL.value, 0.85),
    ("ALG-QUAD-L4-disc", BloomLevel.UNDERSTAND.value, 0.70),
    ("ALG-QUAD-L4-disc", BloomLevel.APPLY.value, 0.66),
    ("ALG-QUAD-L4-disc", BloomLevel.ANALYZE.value, 0.72),
    # vieta: no competency rows → verified_highest_bloom = null
    ("ALG-QUAD-L4-graph", BloomLevel.RECALL.value, 0.79),
    ("ALG-QUAD-L4-graph", BloomLevel.APPLY.value, 0.25),
    ("ALG-QUAD-L4-word", BloomLevel.RECALL.value, 0.68),
    ("ALG-QUAD-L4-word", BloomLevel.APPLY.value, 0.77),
    ("ALG-QUAD-L4-mixed", BloomLevel.RECALL.value, 0.55),
    ("ALG-QUAD-L4-mixed", BloomLevel.APPLY.value, 0.20),
]


def load_bloom_skill_matrix() -> SkillMatrix:
    """Six reusable Bloom skills + full L4 matrix links (not a Bloom tree)."""
    matrix = SkillMatrix()
    for bloom, skill_id in BLOOM_SKILL_IDS.items():
        matrix.add_skill(
            Skill(
                skill_id=skill_id,
                bloom_level=bloom,
                description=_BLOOM_DESCRIPTIONS[bloom],
                subject=None,
            )
        )
    # Optional subject-tagged skill (still matrix-linked, not a KP child).
    matrix.add_skill(
        Skill(
            skill_id="math-quad-model",
            bloom_level=BloomLevel.APPLY.value,
            description="学科专项：一元二次方程应用建模",
            subject=Subject.MATHEMATICS.value,
        )
    )
    for kp_id in ALG_QUAD_L4_IDS:
        for bloom in _L4_CORE_BLOOMS:
            matrix.link(
                KnowledgePointSkill(
                    knowledge_point_id=kp_id,
                    skill_id=BLOOM_SKILL_IDS[bloom],
                )
            )
        matrix.link(
            KnowledgePointSkill(
                knowledge_point_id=kp_id,
                skill_id="math-quad-model",
            )
        )
    # §4b expansion L4s: same four core Bloom skills (no subject skill yet).
    for kp_id in EXPANSION_L4_IDS:
        for bloom in _L4_CORE_BLOOMS:
            matrix.link(
                KnowledgePointSkill(
                    knowledge_point_id=kp_id,
                    skill_id=BLOOM_SKILL_IDS[bloom],
                )
            )
    return matrix


def load_student_a_competency_store() -> CompetencyStore:
    """Bloom vector fixture for student A — Recall≠Apply independent on same L4."""
    store = CompetencyStore()
    sid = str(STUDENT_A_ID)
    for kp_id, bloom, value in _STUDENT_A_COMPETENCY:
        store.upsert(
            MasteryCompetency(
                student_id=sid,
                knowledge_point_id=kp_id,
                bloom_level=bloom,
                value=value,
            )
        )
    return store


# Expected portrait cells (verified_highest @ threshold 0.5) for contract sync checks.
EXPECTED_VERIFIED_HIGHEST: dict[str, str | None] = {
    "ALG-QUAD-L4-concept": BloomLevel.UNDERSTAND.value,
    "ALG-QUAD-L4-complete-square": BloomLevel.RECALL.value,
    "ALG-QUAD-L4-formula": BloomLevel.APPLY.value,
    "ALG-QUAD-L4-factor": BloomLevel.UNDERSTAND.value,
    "ALG-QUAD-L4-disc": BloomLevel.ANALYZE.value,
    "ALG-QUAD-L4-vieta": None,
    "ALG-QUAD-L4-graph": BloomLevel.RECALL.value,
    "ALG-QUAD-L4-word": BloomLevel.APPLY.value,
    "ALG-QUAD-L4-mixed": BloomLevel.RECALL.value,
}
