"""TP-05: skill matrix + mastery_competency query shapes match contracts."""

from __future__ import annotations

from ailos_domain.fixtures import load_student_a, load_student_b
from ailos_domain.knowledge.skill_fixtures import EXPECTED_VERIFIED_HIGHEST

from ailos_api.knowledge import (
    alg_quad_portrait_cells_query,
    knowledge_map_partial_query,
    knowledge_point_skills_query,
    mastery_competencies_query,
    skills_query,
)

SKILL_FIELDS = {"skill_id", "bloom_level", "description", "subject"}
KPS_FIELDS = {"knowledge_point_id", "skill_id"}
COMP_FIELDS = {"student_id", "knowledge_point_id", "bloom_level", "value"}


def test_skills_and_matrix_query_shapes() -> None:
    skills = skills_query()
    assert len(skills) >= 6
    assert all(set(s) == SKILL_FIELDS for s in skills)
    assert {s["bloom_level"] for s in skills} >= {
        "recall",
        "understand",
        "apply",
        "analyze",
        "evaluate",
        "create",
    }
    links = knowledge_point_skills_query()
    assert all(set(a) == KPS_FIELDS for a in links)
    assert any(a["knowledge_point_id"] == "ALG-QUAD-L4-formula" for a in links)


def test_mastery_competency_is_bloom_vector_not_single_mastery() -> None:
    rows = mastery_competencies_query(load_student_a())
    assert rows
    assert all(set(r) == COMP_FIELDS for r in rows)
    assert all("mastery" not in r and "mastery_percent" not in r for r in rows)
    complete = [
        r for r in rows if r["knowledge_point_id"] == "ALG-QUAD-L4-complete-square"
    ]
    by_bloom = {r["bloom_level"]: r["value"] for r in complete}
    assert by_bloom["recall"] > by_bloom["apply"]
    assert mastery_competencies_query(load_student_b()) == []


def test_portrait_cells_derived_from_competency_match_expected() -> None:
    cells = alg_quad_portrait_cells_query(load_student_a())
    by_id = {c["knowledge_point_id"]: c for c in cells}
    for kp_id, expected in EXPECTED_VERIFIED_HIGHEST.items():
        if kp_id == "ALG-QUAD-L4-mixed":
            continue
        assert by_id[kp_id]["verified_highest_bloom"] == expected


def test_knowledge_map_partial_includes_tp05_fields() -> None:
    payload = knowledge_map_partial_query(load_student_a())
    assert set(payload) >= {
        "student_profile",
        "knowledge_points",
        "knowledge_edges",
        "skills",
        "knowledge_point_skills",
        "mastery_competencies",
        "goal_portrait_cells",
    }
    assert payload["skills"]
    assert payload["mastery_competencies"]
