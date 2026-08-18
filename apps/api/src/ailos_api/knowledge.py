"""Knowledge map query adapter — contracts KnowledgeMapQuery fields for TP-04/TP-05/TP-20.

HTTP transport remains skeleton; this module is the real Query shape.
TP-05 adds skills, knowledge_point_skills, mastery_competencies (Bloom vector).
TP-20 adds full KnowledgeMapQuery + GoalPortraitView + mastery_states overlays.
"""

from __future__ import annotations

from typing import Any

from ailos_domain.goal.models import LearningGoal
from ailos_domain.knowledge import (
    dispatchable_edges,
    dispatchable_nodes,
    load_bloom_skill_matrix,
    load_multi_subject_catalog,
    load_student_a_competency_store,
    load_sz_junior_math_graph,
    verified_highest_bloom,
)
from ailos_domain.knowledge.fixtures import ALG_QUAD_L4_IDS
from ailos_domain.student import Student


def _resolve_student(student: Student | None) -> Student:
    if student is not None:
        return student
    from ailos_api.settings_runtime import get_settings_runtime

    return get_settings_runtime().resolve_student()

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

_ANXIETY_THRESHOLD = 0.55
_OTHER_SUBJECTS_NOTE = "其他学科会在启用后出现在这里。"

_PARENT_SCORE: dict[str, Any] = {
    "target_school": "深圳中学",
    "total_target": 603,
    "total_full": 710,
    "subject_targets": [
        {
            "subject": "Mathematics",
            "subject_label_zh": "数学",
            "target_score": 95,
            "full_score": 100,
        }
    ],
}

_WEEK_TRENDS: list[dict[str, Any]] = [
    {"week_label": "本周", "newly_lit_count": 0},
    {"week_label": "上周", "newly_lit_count": 0},
    {"week_label": "两周前", "newly_lit_count": 0},
]


def knowledge_points_query(
    student: Student | None = None,
    *,
    include_non_dispatchable: bool = False,
) -> list[dict[str, Any]]:
    """Return KnowledgePoint dicts (DATABASE_SCHEMA §2 / contracts)."""
    graph = load_multi_subject_catalog()
    if include_non_dispatchable:
        return graph.nodes_as_dicts()
    target = _resolve_student(student)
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
    target = _resolve_student(student)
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
    target = _resolve_student(student)
    store = load_student_a_competency_store()
    sid = str(target.student_id)
    return [r.to_dict() for r in store.all_rows() if r.student_id == sid]


def alg_quad_portrait_cells_query(
    student: Student | None = None,
) -> list[dict[str, Any]]:
    """GoalPortraitL4Cell list derived from mastery_competency (TP-00D field sync)."""
    target = _resolve_student(student)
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
    target = _resolve_student(student)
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


def mastery_states_for_twin(student: Student | None = None) -> list[dict[str, Any]]:
    """MasteryState contract rows from the TP-41 learning loop (no fixture)."""
    del student
    from ailos_api.learning_loop_runtime import get_learning_loop

    return get_learning_loop().mastery_states()


def _summary_tone_from_cells(cells: list[dict[str, Any]]) -> str:
    blooms = [
        c.get("verified_highest_bloom")
        for c in cells
        if c.get("verified_highest_bloom")
    ]
    if not blooms:
        return "none"
    best = max(blooms, key=lambda b: _bloom_rank(str(b)))
    if best in ("analyze", "evaluate", "create"):
        return "analyze"
    if best in ("apply", "understand", "recall"):
        return str(best)
    return "none"


def _goal_view_for_portrait(
    target: Student, goal: LearningGoal | None, l1_ids: list[str]
) -> dict[str, Any]:
    if goal is None:
        return {
            "goal_id": "",
            "student_id": str(target.student_id),
            "title": "先设定目标",
            "success_criteria": "尚未设定 Active Goal，不能进入无目标刷题主路径",
            "deadline": None,
            "domain_ids": [],
            "time_policy_ref": None,
            "target_school": "",
            "reference_cutoff": None,
            "subject_target_profiles": [],
        }
    criteria = goal.success_criteria
    if isinstance(criteria, dict):
        criteria_text = str(criteria.get("description") or criteria)
    else:
        criteria_text = str(criteria)
    return {
        "goal_id": str(goal.goal_id),
        "student_id": str(goal.student_id),
        "title": goal.title,
        "success_criteria": criteria_text,
        "deadline": goal.deadline.isoformat() if goal.deadline else None,
        "domain_ids": list(goal.domain_ids) or l1_ids,
        "time_policy_ref": goal.time_policy_ref,
        "target_school": goal.target_school or "",
        "reference_cutoff": goal.reference_cutoff,
        "subject_target_profiles": [p.to_dict() for p in goal.subject_target_profiles],
    }


def _l2_ids_for_goal(goal: LearningGoal | None, graph: Any) -> set[str]:
    if goal is None:
        return set()
    out: set[str] = set()
    for profile in goal.subject_target_profiles:
        for topic in profile.topic_targets:
            out.add(topic.l2_id)
    for did in goal.domain_ids:
        node = graph.get_node(did)
        if node is None:
            continue
        if int(node.level) == 2:
            out.add(node.id)
            continue
        cur = node
        while cur is not None and int(cur.level) > 2:
            cur = graph.get_node(cur.parent_id) if cur.parent_id else None
        if cur is not None and int(cur.level) == 2:
            out.add(cur.id)
    return out


def goal_portrait_query(
    student: Student | None = None,
    *,
    anxiety: float | None = None,
    goal: LearningGoal | None = None,
) -> dict[str, Any]:
    """Full GoalPortraitView — panorama from KG; Goal from live loop (no golden)."""
    target = _resolve_student(student)
    graph = load_sz_junior_math_graph()
    focus_l2 = _l2_ids_for_goal(goal, graph)
    cells = alg_quad_portrait_cells_query(target)
    # Only treat ALG-QUAD mosaic as lit when the Active Goal targets it.
    if "ALG-QUAD" not in focus_l2:
        cells = [
            {**c, "lit": False, "verified_highest_bloom": None} for c in cells
        ]
    lit_count = sum(1 for c in cells if c["lit"])
    anxiety_val = 0.5 if anxiety is None else float(anxiety)

    l1_nodes = sorted(graph.nodes(level=1), key=lambda n: n.id)
    panorama: list[dict[str, Any]] = []
    for l1 in l1_nodes:
        l2_nodes = sorted(
            [n for n in graph.nodes(level=2) if n.parent_id == l1.id],
            key=lambda n: n.id,
        )
        topics: list[dict[str, Any]] = []
        for l2 in l2_nodes:
            if l2.id in focus_l2:
                if l2.id == "ALG-QUAD":
                    topics.append(
                        {
                            "l2_id": l2.id,
                            "name": l2.name,
                            "l4_status": "expanded",
                            "lit_count": lit_count,
                            "total_count": len(cells),
                            "summary_tone": _summary_tone_from_cells(cells),
                        }
                    )
                else:
                    l4s = [n for n in graph.nodes(level=4) if _l2_parent(graph, n.id) == l2.id]
                    topics.append(
                        {
                            "l2_id": l2.id,
                            "name": l2.name,
                            "l4_status": "expanded",
                            "lit_count": 0,
                            "total_count": len(l4s),
                            "summary_tone": "none",
                        }
                    )
            else:
                topics.append(
                    {
                        "l2_id": l2.id,
                        "name": l2.name,
                        "l4_status": "pending",
                        "lit_count": 0,
                        "total_count": 0,
                        "summary_tone": "none",
                    }
                )
        panorama.append({"l1_id": l1.id, "name": l1.name, "topics": topics})

    topic_rows: list[dict[str, Any]] = []
    for l2_id in sorted(focus_l2) or ["ALG-QUAD"]:
        node = graph.get_node(l2_id)
        if node is None:
            continue
        if l2_id == "ALG-QUAD":
            topic_rows.append(
                {
                    "l2_id": "ALG-QUAD",
                    "name": node.name,
                    "lit_count": lit_count,
                    "total_count": len(cells),
                    "cells": cells,
                }
            )
        else:
            topic_rows.append(
                {
                    "l2_id": l2_id,
                    "name": node.name,
                    "lit_count": 0,
                    "total_count": 0,
                    "cells": [],
                }
            )

    return {
        "goal": _goal_view_for_portrait(target, goal, [n.id for n in l1_nodes]),
        "panorama": panorama,
        "topics": topic_rows,
        "week_trends": list(_WEEK_TRENDS),
        "anxiety_threshold": _ANXIETY_THRESHOLD,
        "anxiety_softened": anxiety_val > _ANXIETY_THRESHOLD,
        "other_subjects_note": _OTHER_SUBJECTS_NOTE,
        "parent_score_config": dict(_PARENT_SCORE),
    }


def _l2_parent(graph: Any, node_id: str) -> str | None:
    node = graph.get_node(node_id)
    while node is not None:
        if int(node.level) == 2:
            return node.id
        node = graph.get_node(node.parent_id) if node.parent_id else None
    return None


def knowledge_map_query(student: Student | None = None) -> dict[str, Any]:
    """Full KnowledgeMapQuery — contracts field names (TP-20)."""
    target = _resolve_student(student)
    return {
        "student_profile": target.to_profile_dict(),
        "knowledge_points": knowledge_points_query(target),
        "knowledge_edges": knowledge_edges_query(target),
        "skills": skills_query(),
        "knowledge_point_skills": knowledge_point_skills_query(),
        "mastery_states": mastery_states_for_twin(target),
        "mastery_competencies": mastery_competencies_query(target),
        "goal_portrait": goal_portrait_query(target),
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
    return _BLOOM_RANK.get(level, 0)
