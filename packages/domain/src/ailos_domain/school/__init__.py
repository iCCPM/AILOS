"""School Context — calendar / exam_schedule / homework; school is primary system.

Authority: docs/AILOS_SCHOOL_CONTEXT.md
Official ClassSchedule sync: architecture placeholder only (TP-23).
"""

from ailos_domain.school.errors import (
    ClassScheduleSyncNotImplemented,
    SchoolError,
)
from ailos_domain.school.models import (
    DEFAULT_EXAM_DURATION,
    ExamSchedule,
    HomeworkItem,
    HomeworkStatus,
    SchoolCalendar,
    SchoolCalendarDay,
    SchoolRegistry,
    default_phase1_calendar,
    new_exam_id,
    new_homework_id,
)
from ailos_domain.school.service import (
    EVENT_EXAM_SCHEDULED,
    EVENT_HOMEWORK_CAPTURED,
    SCHOOL_EVENT_TYPES,
    SchoolService,
)
from ailos_domain.school.sync import (
    PLACEHOLDER_MESSAGE,
    PLACEHOLDER_STATUS,
    ClassScheduleSyncPlaceholder,
    ClassScheduleSyncPort,
    NullClassScheduleSync,
)

__all__ = [
    "DEFAULT_EXAM_DURATION",
    "EVENT_EXAM_SCHEDULED",
    "EVENT_HOMEWORK_CAPTURED",
    "PLACEHOLDER_MESSAGE",
    "PLACEHOLDER_STATUS",
    "SCHOOL_EVENT_TYPES",
    "ClassScheduleSyncNotImplemented",
    "ClassScheduleSyncPlaceholder",
    "ClassScheduleSyncPort",
    "ExamSchedule",
    "HomeworkItem",
    "HomeworkStatus",
    "NullClassScheduleSync",
    "SchoolCalendar",
    "SchoolCalendarDay",
    "SchoolError",
    "SchoolRegistry",
    "SchoolService",
    "default_phase1_calendar",
    "new_exam_id",
    "new_homework_id",
]
