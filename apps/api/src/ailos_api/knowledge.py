"""Knowledge map query adapter — contracts KnowledgeMapQuery fields for TP-04/TP-05.

HTTP transport remains skeleton; this module is the real Query shape.
TP-05 adds skills, knowledge_point_skills, mastery_competencies (Bloom vector).
"""

from __future__ import annotations

from typing import Any

from ailos_domain.fixtures import load_student_a
from ailos_domain.knowledge import (
    dispatchable_edges,
    dispatchable_nodes,
    load_bloom_skill_matrix,
    load_multi_subject_catalog,
    load_student_a_competency_store,
    verified_highest_bloom,
)
from ailos_domain.knowledge.fixtures import ALG_QUAD_L4_IDS
from ailos_domain.student import Student

# Portrait cell names aligned with apps/web goal_portrait.json (TP-00D).
_ALG_QUAD_L4_NAMES: dict[str, str] = {
    "ALG-QUAD-L4-concept": "概念与一般形式",
    "ALG-QUAD-L4-complete-square": "配方法",
    "ALG-QUAD-L4-formula": "公式法",
    "ALG-QUAD-L4-factor": "因式分解法",
    "ALG-QUAD-L4-disc": "判别式",
    "ALG-QUAD-L4-vieta": "根与系数",
    "ALG-QUAD-L4-graph": "图象联系",
    "ALG-QUAD-L4-word": "应用题建模",
    "ALG-QUAD-L4-mixed": "综合题",
}

_TARGET_BLOOM = "apply"
# Mosaic drills exclude mixed (Derived L4) — matches TP-00D mock target_l4_ids.
_PORTRAIT_L4_IDS: tuple[str, ...] = tuple(
    kid for kid in ALG_QUAD_L4_IDS if kid != "ALG-QUAD-L4-mixed"
)


def knowledge_points_query(
    student: Student | None = None,
    *,
    include_non_dispatchable: bool = False,
) -> list[dict[str, Any]]:
    """Return KnowledgePoint dicts (DATABASE_SCHEMA §2 / contracts)."""
    graph = load_multi_subject_catalog()
    if include_non_dispatchable:
        return graph.nodes_as_dicts()
    target = student if student is not None else load_student_a()
    return [n.to_dict() for n in dispatchable_nodes(target, graph)]


def knowledge_edges_query(
    student: Student | None = None,
    *,
    include_non_dispatchable: bool = False,
) -> list[dict[str, Any]]:
    """Return KnowledgeEdge dicts (from_id / to_id / type)."""
    graph = load_multi_subject_catalog()
    if include_non_dispatchable:
        return graph.edges_as_dicts()
    target = student if student is not None else load_student_a()
    return [e.to_dict() for e in dispatchable_edges(target, graph)]


def skills_query() -> list[dict[str, Any]]:
    """Reusable Skill catalog (DATABASE_SCHEMA §3)."""
    return load_bloom_skill_matrix().skills_as_dicts()


def knowledge_point_skills_query() -> list[dict[str, Any]]:
    """KP×Skill matrix links — not a Bloom subtree."""
    return load_bloom_skill_matrix().links_as_dicts()


def mastery_competencies_query(student: Student | None = None) -> list[dict[str, Any]]:
    """Bloom vector rows for the student (no collapsed mastery column).

    Phase 1 fixture store is student-A scoped; other students return [].
    """
    target = student if student is not None else load_student_a()
    store = load_student_a_competency_store()
    sid = str(target.student_id)
    return [r.to_dict() for r in store.all_rows() if r.student_id == sid]


def alg_quad_portrait_cells_query(
    student: Student | None = None,
) -> list[dict[str, Any]]:
    """GoalPortraitL4Cell list derived from mastery_competency (TP-00D field sync)."""
    target = student if student is not None else load_student_a()
    store = load_student_a_competency_store()
    cells: list[dict[str, Any]] = []
    for kp_id in _PORTRAIT_L4_IDS:
        verified = verified_highest_bloom(store, target.student_id, kp_id)
        lit = verified is not None and _bloom_rank(verified) >= _bloom_rank(_TARGET_BLOOM)
        cells.append(
            {
                "knowledge_point_id": kp_id,
                "name": _ALG_QUAD_L4_NAMES[kp_id],
                "verified_highest_bloom": verified,
                "target_bloom_level": _TARGET_BLOOM,
                "lit": lit,
            }
        )
    return cells


def knowledge_map_partial_query(student: Student | None = None) -> dict[str, Any]:
    """Student-scoped map payload aligned with KnowledgeMapQuery core fields.

    mastery_states remain later TPs; goal_portrait mosaic cells are competency-derived.
    """
    target = student if student is not None else load_student_a()
    cells = alg_quad_portrait_cells_query(target)
    return {
        "student_profile": target.to_profile_dict(),
        "knowledge_points": knowledge_points_query(target),
        "knowledge_edges": knowledge_edges_query(target),
        "skills": skills_query(),
        "knowledge_point_skills": knowledge_point_skills_query(),
        "mastery_competencies": mastery_competencies_query(target),
        "goal_portrait_cells": cells,
    }


_BLOOM_RANK = {
    "recall": 1,
    "understand": 2,
    "apply": 3,
    "analyze": 4,
    "evaluate": 5,
    "create": 6,
}


def _bloom_rank(level: str) -> int:
    return _BLOOM_RANK[level]
