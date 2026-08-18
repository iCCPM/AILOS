"""TimeProfile value objects — DOMAIN_MODEL §4; referenced by goal.time_policy_ref.

All durations/windows come from declared data. Forbidden: hard-coded daily hours.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Any
from uuid import UUID


class TimeProfileError(ValueError):
    """Invalid TimeProfile fields."""


class TimeWindowConflictError(TimeProfileError):
    """Overlapping declared windows — must fail, never silent merge/truncate."""


class ExceptionKind(StrEnum):
    EXAM_DAY = "exam_day"
    LEAVE = "leave"
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class WeeklyRule:
    """Recurring weekly availability (calendar weekday). Minutes are local clock."""

    weekday: int  # Monday=0 … Sunday=6 (datetime.weekday)
    start_minute: int  # [0, 24*60)
    end_minute: int  # (start, 24*60]

    def __post_init__(self) -> None:
        if not (0 <= self.weekday <= 6):
            raise TimeProfileError(f"weekday must be 0..6, got {self.weekday}")
        if not (0 <= self.start_minute < self.end_minute <= 24 * 60):
            raise TimeProfileError(
                f"invalid weekly rule minutes [{self.start_minute}, {self.end_minute})"
            )

    @property
    def duration_minutes(self) -> int:
        return self.end_minute - self.start_minute

    def to_dict(self) -> dict[str, Any]:
        return {
            "weekday": self.weekday,
            "start_minute": self.start_minute,
            "end_minute": self.end_minute,
        }


@dataclass(frozen=True, slots=True)
class TimeException:
    """One-day exception that removes weekly availability (exam / leave / blocked)."""

    on_date: date
    kind: ExceptionKind
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "on_date": self.on_date.isoformat(),
            "kind": self.kind.value,
            "note": self.note,
        }


@dataclass(frozen=True, slots=True)
class FragmentSlot:
    """One-off declared availability fragment (not a hard-coded default)."""

    start: datetime
    end: datetime
    label: str | None = None

    def __post_init__(self) -> None:
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise TimeProfileError("fragment slot datetimes must be timezone-aware")
        if self.end <= self.start:
            raise TimeProfileError("fragment slot end must be after start")

    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "label": self.label,
        }


@dataclass(frozen=True, slots=True)
class ComplianceHistoryPlaceholder:
    """Historical adherence fields — Phase 1 placeholders only (no scoring logic)."""

    observed_sessions: int = 0
    on_time_ratio: float | None = None
    last_observed_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "observed_sessions": self.observed_sessions,
            "on_time_ratio": self.on_time_ratio,
            "last_observed_at": (
                self.last_observed_at.isoformat() if self.last_observed_at else None
            ),
        }


@dataclass(frozen=True, slots=True)
class DeclaredWindow:
    """Concrete half-open availability interval [start, end) after expansion."""

    start: datetime
    end: datetime
    source: str  # "weekly" | "fragment"

    def __post_init__(self) -> None:
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise TimeProfileError("declared windows must be timezone-aware")
        if self.end <= self.start:
            raise TimeProfileError("window end must be after start")

    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)

    def overlaps(self, other: DeclaredWindow) -> bool:
        return self.start < other.end and other.start < self.end

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "source": self.source,
            "duration_minutes": self.duration_minutes,
        }


@dataclass(frozen=True, slots=True)
class TimeProfile:
    """Student aggregate value object. ``time_policy_id`` == goal.time_policy_ref."""

    time_policy_id: str
    student_id: UUID
    weekly_rules: tuple[WeeklyRule, ...] = ()
    exceptions: tuple[TimeException, ...] = ()
    fragment_slots: tuple[FragmentSlot, ...] = ()
    compliance_history: ComplianceHistoryPlaceholder = field(
        default_factory=ComplianceHistoryPlaceholder
    )
    timezone_name: str = "Asia/Shanghai"

    def __post_init__(self) -> None:
        if not self.time_policy_id.strip():
            raise TimeProfileError("time_policy_id must be non-empty")
        object.__setattr__(self, "weekly_rules", tuple(self.weekly_rules))
        object.__setattr__(self, "exceptions", tuple(self.exceptions))
        object.__setattr__(self, "fragment_slots", tuple(self.fragment_slots))

    @property
    def time_policy_ref(self) -> str:
        """Alias aligning with LearningGoal.time_policy_ref naming."""
        return self.time_policy_id

    def to_dict(self) -> dict[str, Any]:
        return {
            "time_policy_id": self.time_policy_id,
            "time_policy_ref": self.time_policy_ref,
            "student_id": str(self.student_id),
            "weekly_rules": [r.to_dict() for r in self.weekly_rules],
            "exceptions": [e.to_dict() for e in self.exceptions],
            "fragment_slots": [f.to_dict() for f in self.fragment_slots],
            "compliance_history": self.compliance_history.to_dict(),
            "timezone_name": self.timezone_name,
        }


def assert_no_overlapping_windows(windows: Sequence[DeclaredWindow]) -> None:
    """AC / T-T1: overlapping declared availability must fail loudly."""
    ordered = sorted(windows, key=lambda w: (w.start, w.end))
    for i in range(len(ordered)):
        for j in range(i + 1, len(ordered)):
            if ordered[i].overlaps(ordered[j]):
                raise TimeWindowConflictError(
                    f"overlapping time windows: "
                    f"{ordered[i].start.isoformat()}–{ordered[i].end.isoformat()} "
                    f"vs {ordered[j].start.isoformat()}–{ordered[j].end.isoformat()}"
                )


def expand_availability(
    profile: TimeProfile,
    *,
    horizon_start: datetime,
    horizon_end: datetime,
    reject_overlaps: bool = True,
) -> tuple[DeclaredWindow, ...]:
    """Materialize declared weekly + fragment windows inside [horizon_start, horizon_end).

    Exceptions remove that calendar day's weekly windows. No hard-coded hours.
    """
    if horizon_start.tzinfo is None or horizon_end.tzinfo is None:
        raise TimeProfileError("horizon datetimes must be timezone-aware")
    if horizon_end <= horizon_start:
        raise TimeProfileError("horizon_end must be after horizon_start")

    blocked_dates = {ex.on_date for ex in profile.exceptions}
    windows: list[DeclaredWindow] = []

    day = horizon_start.date()
    last = (horizon_end - timedelta(microseconds=1)).date()
    while day <= last:
        if day not in blocked_dates:
            for rule in profile.weekly_rules:
                if rule.weekday != day.weekday():
                    continue
                start = datetime.combine(day, time.min, tzinfo=horizon_start.tzinfo) + timedelta(
                    minutes=rule.start_minute
                )
                end = datetime.combine(day, time.min, tzinfo=horizon_start.tzinfo) + timedelta(
                    minutes=rule.end_minute
                )
                clipped = _clip(start, end, horizon_start, horizon_end)
                if clipped is not None:
                    windows.append(
                        DeclaredWindow(start=clipped[0], end=clipped[1], source="weekly")
                    )
        day += timedelta(days=1)

    for frag in profile.fragment_slots:
        clipped = _clip(frag.start, frag.end, horizon_start, horizon_end)
        if clipped is not None:
            windows.append(
                DeclaredWindow(start=clipped[0], end=clipped[1], source="fragment")
            )

    if reject_overlaps:
        assert_no_overlapping_windows(windows)
    return tuple(sorted(windows, key=lambda w: w.start))


def _clip(
    start: datetime,
    end: datetime,
    horizon_start: datetime,
    horizon_end: datetime,
) -> tuple[datetime, datetime] | None:
    lo = max(start, horizon_start)
    hi = min(end, horizon_end)
    if hi <= lo:
        return None
    return lo, hi


def total_available_minutes(windows: Sequence[DeclaredWindow]) -> int:
    return sum(w.duration_minutes for w in windows)
