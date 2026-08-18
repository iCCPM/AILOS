"""Query gateway — Interface-facing read API (contracts Query shapes).

Delegates to existing query adapters. Does not expose domain types to Web.
"""

from __future__ import annotations

from typing import Any

from ailos_domain.fixtures import STUDENT_B_ID, student_b_profile
from ailos_domain.student import Student

from ailos_api import knowledge as knowledge_queries
from ailos_api.settings_runtime import get_settings_runtime


class QueryGateway:
    """Application read port. Web reaches domain state only via these methods."""

    def knowledge_map_partial(self, student: Student | None = None) -> dict[str, Any]:
        return knowledge_queries.knowledge_map_partial_query(student)

    def knowledge_points(
        self,
        student: Student | None = None,
        *,
        include_non_dispatchable: bool = False,
    ) -> list[dict[str, Any]]:
        return knowledge_queries.knowledge_points_query(
            student, include_non_dispatchable=include_non_dispatchable
        )

    def knowledge_edges(
        self,
        student: Student | None = None,
        *,
        include_non_dispatchable: bool = False,
    ) -> list[dict[str, Any]]:
        return knowledge_queries.knowledge_edges_query(
            student, include_non_dispatchable=include_non_dispatchable
        )

    def skills(self) -> list[dict[str, Any]]:
        return knowledge_queries.skills_query()

    def knowledge_point_skills(self) -> list[dict[str, Any]]:
        return knowledge_queries.knowledge_point_skills_query()

    def mastery_competencies(self, student: Student | None = None) -> list[dict[str, Any]]:
        return knowledge_queries.mastery_competencies_query(student)

    def student_profile_a(self) -> dict[str, Any]:
        return get_settings_runtime().resolve_student().to_profile_dict()

    def student_profile_b(self) -> dict[str, Any]:
        # Profile B remains a read-only catalog fixture for contrast tests.
        return Student(
            student_id=STUDENT_B_ID,
            account_id=STUDENT_B_ID,
            profile=student_b_profile(),
        ).to_profile_dict()


_GATEWAY = QueryGateway()


def get_query_gateway() -> QueryGateway:
    return _GATEWAY
