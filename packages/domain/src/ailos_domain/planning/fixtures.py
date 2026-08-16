"""Planning fixtures — 整式→二次函数 critical-chain gap + exam 48h occupancy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning.chain import QUAD_CHAIN_MIN_PATH
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy, OccupancySource
from ailos_domain.time.profile import DeclaredWindow


def unmastered_display_mastery_for_quad_path(
    *,
    mastered_extra: dict[str, float] | None = None,
) -> dict[str, float]:
    """All nodes on FUN-QUAD closure at 0.0 mastery (forces full chain into U)."""
    graph = load_sz_junior_math_graph()
    closure = graph.prerequisite_closure("FUN-QUAD")
    mastery = {nid: 0.0 for nid in closure}
    if mastered_extra:
        mastery.update(mastered_extra)
    return mastery


def exam_within_48h_occupancy(
    *,
    now: datetime | None = None,
    hours_until_exam: float = 24.0,
    duration_hours: float = 2.0,
) -> DeclaredSchoolOccupancy:
    """TP-12 DeclaredSchoolOccupancy fixture (TP-23 will swap source entity)."""
    clock = now or datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    start = clock + timedelta(hours=hours_until_exam)
    return DeclaredSchoolOccupancy(
        occupancy_id="exam:math:midterm-fixture",
        start=start,
        end=start + timedelta(hours=duration_hours),
        source=OccupancySource.EXAM_SCHEDULE,
        label="校内数学考试（48h 夹具）",
    )


def generous_evening_windows(
    *,
    start: datetime | None = None,
    days: int = 14,
    hours: int = 4,
) -> tuple[DeclaredWindow, ...]:
    """Enough capacity for chain+buffer smoke schedules."""
    base = start or datetime(2026, 8, 17, 18, 0, tzinfo=UTC)
    windows: list[DeclaredWindow] = []
    for d in range(days):
        s = base + timedelta(days=d)
        windows.append(
            DeclaredWindow(
                start=s,
                end=s + timedelta(hours=hours),
                source="weekly",
            )
        )
    return tuple(windows)


def tight_window_for_infeasible(
    *,
    start: datetime | None = None,
    minutes: int = 20,
) -> tuple[DeclaredWindow, ...]:
    s = start or datetime(2026, 8, 17, 18, 0, tzinfo=UTC)
    return (
        DeclaredWindow(
            start=s,
            end=s + timedelta(minutes=minutes),
            source="weekly",
        ),
    )


__all__ = [
    "QUAD_CHAIN_MIN_PATH",
    "exam_within_48h_occupancy",
    "generous_evening_windows",
    "tight_window_for_infeasible",
    "unmastered_display_mastery_for_quad_path",
]
