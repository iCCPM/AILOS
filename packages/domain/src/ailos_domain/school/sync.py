"""Official ClassSchedule sync — architecture placeholder only (TP-23).

P1: interface + table-shaped stub; no sync logic, no external API calls.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ailos_domain.school.errors import ClassScheduleSyncNotImplemented

PLACEHOLDER_STATUS = "architecture_placeholder"
PLACEHOLDER_MESSAGE = (
    "官方课表同步仅架构占位（TP-23）；Phase 1 用手录考试日与作业拍照。"
)


@dataclass(frozen=True, slots=True)
class ClassScheduleSyncPlaceholder:
    status: str = PLACEHOLDER_STATUS
    message: str = PLACEHOLDER_MESSAGE

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "message": self.message}


class ClassScheduleSyncPort(Protocol):
    """Reserved port for official timetable sync — must not be implemented in P1."""

    def sync_from_official(self, *, student_id: str) -> None: ...


@dataclass
class NullClassScheduleSync:
    """Explicit no-op that refuses implementation (architecture placeholder)."""

    def sync_from_official(self, *, student_id: str) -> None:
        del student_id
        raise ClassScheduleSyncNotImplemented(PLACEHOLDER_MESSAGE)

    def placeholder(self) -> ClassScheduleSyncPlaceholder:
        return ClassScheduleSyncPlaceholder()
