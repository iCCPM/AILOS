"""Dispatch filter — enablement is student config only (T-SCP1 / A1).

Non-enabled subject nodes may exist in the catalog but must not be dispatched.
"""

from __future__ import annotations

from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import KnowledgeEdge, KnowledgePoint
from ailos_domain.student import Student, SubjectNotEnabledError
from ailos_domain.subjects import Subject


class SubjectNotEnabledForDispatchError(SubjectNotEnabledError):
    """Raised when a node/subject would be dispatched outside enabled_subjects."""


def is_dispatchable_to(student: Student, node: KnowledgePoint) -> bool:
    """Dispatch requires subject ∈ enabled_subjects (no hardcoded subject ban)."""
    if not student.subject_enabled(node.subject):
        return False
    pack = node.content_pack
    if pack is not None and pack not in student.content_packs_enabled:
        return False
    return True


def assert_dispatchable(student: Student, node: KnowledgePoint) -> None:
    if not is_dispatchable_to(student, node):
        raise SubjectNotEnabledForDispatchError(
            f"node {node.id!r} subject={node.subject!r} not dispatchable to "
            f"student {student.student_id} "
            f"(enabled_subjects={sorted(student.enabled_subjects)}, "
            f"content_packs_enabled={sorted(student.content_packs_enabled)})"
        )


def dispatchable_nodes(
    student: Student,
    graph: KnowledgeGraph,
    *,
    level: int | None = None,
) -> tuple[KnowledgePoint, ...]:
    return tuple(
        n
        for n in graph.nodes(level=level)
        if is_dispatchable_to(student, n)
    )


def dispatchable_edges(
    student: Student,
    graph: KnowledgeGraph,
) -> tuple[KnowledgeEdge, ...]:
    """Edges whose endpoints are both dispatchable to the student."""
    allowed = {n.id for n in dispatchable_nodes(student, graph)}
    return tuple(
        e for e in graph.edges() if e.from_id in allowed and e.to_id in allowed
    )


def subjects_modelable() -> frozenset[str]:
    """Domain always models all subjects; enablement is per-student config."""
    return frozenset(s.value for s in Subject)
