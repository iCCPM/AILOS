"""TP-04: knowledge map query shapes match contracts / schema fields."""

from __future__ import annotations

from ailos_domain.fixtures import load_student_a, load_student_b
from ailos_domain.subjects import Subject

from ailos_api.knowledge import (
    knowledge_edges_query,
    knowledge_map_partial_query,
    knowledge_points_query,
)

KP_FIELDS = {
    "id",
    "subject",
    "stage",
    "level",
    "parent_id",
    "name",
    "description",
    "grade",
    "difficulty",
    "importance",
    "estimated_learning_time_min",
    "exam_weight",
    "content_pack",
    "status",
    "bnup_ref",
    "curriculum_ref",
}


def test_knowledge_map_partial_query_for_student_a() -> None:
    payload = knowledge_map_partial_query(load_student_a())
    assert set(payload) == {
        "student_profile",
        "knowledge_points",
        "knowledge_edges",
        "skills",
        "knowledge_point_skills",
        "mastery_competencies",
        "goal_portrait_cells",
    }
    assert payload["student_profile"]["enabled_subjects"] == ["Mathematics"]
    points = payload["knowledge_points"]
    assert len(points) >= 53 + 6  # L2 + L1 at minimum
    assert all(set(p) == KP_FIELDS for p in points)
    assert all(p["subject"] == Subject.MATHEMATICS.value for p in points)
    assert {e["type"] for e in payload["knowledge_edges"]} >= {
        "Prerequisite",
        "Contains",
    }
    assert payload["skills"]
    assert payload["mastery_competencies"]
    assert len(payload["goal_portrait_cells"]) == 8


def test_full_catalog_includes_physics_but_student_a_dispatch_excludes_it() -> None:
    full = knowledge_points_query(include_non_dispatchable=True)
    assert any(p["id"] == "PHY-CIRCUIT" for p in full)
    a_view = knowledge_points_query(load_student_a())
    assert all(p["id"] != "PHY-CIRCUIT" for p in a_view)
    assert knowledge_points_query(load_student_b()) == []
    assert knowledge_edges_query(load_student_b()) == []
