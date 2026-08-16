"""Knowledge map query adapter — contracts KnowledgeMapQuery fields for TP-04/TP-05/TP-20.

HTTP transport remains skeleton; this module is the real Query shape.
TP-05 adds skills, knowledge_point_skills, mastery_competencies (Bloom vector).
TP-20 adds full KnowledgeMapQuery + GoalPortraitView + mastery_states overlays.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from ailos_domain.constraint.fixtures import GOLDEN_GOAL_ID
from ailos_domain.fixtures import load_student_a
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
from ailos_domain.mastery.blend import BLEND_FORMULA_VERSION, evidence_insufficient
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
    {"week_label": "本周", "newly_lit_count": 2},
    {"week_label": "上周", "newly_lit_count": 1},
    {"week_label": "两周前", "newly_lit_count": 0},
]

_MASTERY_FIXTURE: dict[str, dict[str, float | int | str | None]] = {
    "ALG-QUAD-L4-disc": {
        "p_know": 0.48,
        "retrievability": 0.41,
        "stability_days": 3.2,
        "difficulty": 5.4,
        "display_mastery": 0.3995,
        "observation_count": 6,
        "fsrs_due_at": "2026-08-16T02:00:00Z",
        "last_rating": 2,
    },
    "ALG-QUAD-L4-formula": {
        "p_know": 0.66,
        "retrievability": 0.72,
        "stability_days": 8.1,
        "difficulty": 4.8,
        "display_mastery": 0.619,
        "observation_count": 8,
        "fsrs_due_at": "2026-08-18T08:00:00Z",
        "last_rating": 3,
    },
}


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


def mastery_states_for_twin(student: Student | None = None) -> list[dict[str, Any]]:
    """MasteryState contract rows (TP-10 overlays) for Twin / map."""
    target = student if student is not None else load_student_a()
    sid = str(target.student_id)
    now = datetime(2026, 8, 15, 12, 0, tzinfo=UTC)
    rows: list[dict[str, Any]] = []
    for kp_id, meta in _MASTERY_FIXTURE.items():
        obs = int(meta["observation_count"])  # type: ignore[arg-type]
        rows.append(
            {
                "student_id": sid,
                "knowledge_point_id": kp_id,
                "p_know": meta["p_know"],
                "p_init": 0.3,
                "p_learn": 0.2,
                "p_slip": 0.1,
                "p_guess": 0.2,
                "retrievability": meta["retrievability"],
                "stability_days": meta["stability_days"],
                "difficulty": meta["difficulty"],
                "fsrs_due_at": meta["fsrs_due_at"],
                "last_rating": meta["last_rating"],
                "transfer_readiness": 0.2,
                "confidence_of_estimate": 0.55,
                "grain": "l4",
                "algorithm_bkt": "bkt:v1",
                "algorithm_fsrs": "fsrs:v6",
                "updated_at": now.isoformat().replace("+00:00", "Z"),
                "last_event_id": str(uuid5(NAMESPACE_URL, f"mastery:{kp_id}")),
                "display_mastery": meta["display_mastery"],
                "observation_count": obs,
                "blend_formula_version": BLEND_FORMULA_VERSION,
                "evidence_insufficient": evidence_insufficient(obs),
            }
        )
    return rows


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


def goal_portrait_query(
    student: Student | None = None,
    *,
    anxiety: float | None = None,
) -> dict[str, Any]:
    """Full GoalPortraitView — panorama from KG + ALG-QUAD mosaic from competency."""
    target = student if student is not None else load_student_a()
    graph = load_sz_junior_math_graph()
    cells = alg_quad_portrait_cells_query(target)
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

    return {
        "goal": {
            "goal_id": str(GOLDEN_GOAL_ID),
            "student_id": str(target.student_id),
            "title": "冲刺深圳中学",
            "success_criteria": "一元二次方程相关技能达到考纲目标能力层级",
            "deadline": "2027-06-15T00:00:00Z",
            "domain_ids": [n.id for n in l1_nodes],
            "time_policy_ref": None,
            "target_school": "深圳中学",
            "reference_cutoff": 603,
            "subject_target_profiles": [
                {
                    "subject": "Mathematics",
                    "topic_targets": [
                        {
                            "l2_id": "ALG-QUAD",
                            "target_bloom_level": _TARGET_BLOOM,
                            "target_l4_ids": list(_PORTRAIT_L4_IDS),
                        }
                    ],
                }
            ],
        },
        "panorama": panorama,
        "topics": [
            {
                "l2_id": "ALG-QUAD",
                "name": "一元二次方程",
                "lit_count": lit_count,
                "total_count": len(cells),
                "cells": cells,
            }
        ],
        "week_trends": list(_WEEK_TRENDS),
        "anxiety_threshold": _ANXIETY_THRESHOLD,
        "anxiety_softened": anxiety_val > _ANXIETY_THRESHOLD,
        "other_subjects_note": _OTHER_SUBJECTS_NOTE,
        "parent_score_config": dict(_PARENT_SCORE),
    }


def knowledge_map_query(student: Student | None = None) -> dict[str, Any]:
    """Full KnowledgeMapQuery — contracts field names (TP-20)."""
    target = student if student is not None else load_student_a()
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
