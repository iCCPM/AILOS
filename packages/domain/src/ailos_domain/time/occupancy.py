"""School occupancy hard constraints — CCPM §5 / SCHOOL_CONTEXT.

TP-23 will plug ClassSchedule / ExamSchedule into the same DeclaredSchoolOccupancy
shape; this TP uses declared windows as fixtures. Interface must stay stable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from ailos_domain.time.profile import DeclaredWindow, TimeProfileError


class OccupancySource(StrEnum):
    """Provenance of a school hard block. TP-23 may add class_schedule / exam_schedule."""

    DECLARED = "declared"
    CLASS_SCHEDULE = "class_schedule"  # reserved for TP-23
    EXAM_SCHEDULE = "exam_schedule"  # reserved for TP-23
    HOMEWORK = "homework"  # reserved for TP-23


@dataclass(frozen=True, slots=True)
class DeclaredSchoolOccupancy:
    """Hard, non-preemptible school window. System tasks must not occupy these slots."""

    occupancy_id: str
    start: datetime
    end: datetime
    source: OccupancySource = OccupancySource.DECLARED
    label: str | None = None

    def __post_init__(self) -> None:
        if not self.occupancy_id.strip():
            raise TimeProfileError("occupancy_id must be non-empty")
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise TimeProfileError("school occupancy datetimes must be timezone-aware")
        if self.end <= self.start:
            raise TimeProfileError("school occupancy end must be after start")

    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)

    def intersects(self, start: datetime, end: datetime) -> bool:
        return start < self.end and end > self.start

    def to_dict(self) -> dict[str, Any]:
        return {
            "occupancy_id": self.occupancy_id,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "source": self.source.value,
            "label": self.label,
        }


def subtract_school_occupancy(
    available: Sequence[DeclaredWindow],
    school: Sequence[DeclaredSchoolOccupancy],
) -> tuple[DeclaredWindow, ...]:
    """Remove school hard blocks from student availability (system must not use them)."""
    if not school:
        return tuple(available)
    result: list[DeclaredWindow] = []
    for window in available:
        pieces = [(window.start, window.end)]
        for block in school:
            next_pieces: list[tuple[datetime, datetime]] = []
            for lo, hi in pieces:
                if not (lo < block.end and block.start < hi):
                    next_pieces.append((lo, hi))
                    continue
                if lo < block.start:
                    next_pieces.append((lo, min(hi, block.start)))
                if block.end < hi:
                    next_pieces.append((max(lo, block.end), hi))
            pieces = [(a, b) for a, b in next_pieces if b > a]
        for lo, hi in pieces:
            result.append(DeclaredWindow(start=lo, end=hi, source=window.source))
    return tuple(sorted(result, key=lambda w: w.start))
