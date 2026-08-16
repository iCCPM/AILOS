"""TP-12: TimeProfile value objects + overlap conflict (T-T1)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.time import (
    ComplianceHistoryPlaceholder,
    FragmentSlot,
    TimeException,
    TimeProfile,
    TimeWindowConflictError,
    WeeklyRule,
    assert_no_overlapping_windows,
    expand_availability,
    total_available_minutes,
)
from ailos_domain.time.profile import DeclaredWindow, ExceptionKind


def _horizon() -> tuple[datetime, datetime]:
    start = datetime(2026, 8, 17, 0, 0, tzinfo=UTC)  # Monday
    end = start + timedelta(days=7)
    return start, end


def test_time_policy_id_aligns_with_goal_time_policy_ref() -> None:
    profile = TimeProfile(
        time_policy_id="time-policy:student-a-v1",
        student_id=STUDENT_A_ID,
        weekly_rules=(WeeklyRule(weekday=0, start_minute=18 * 60, end_minute=20 * 60),),
    )
    assert profile.time_policy_ref == profile.time_policy_id == "time-policy:student-a-v1"
    student = load_student_a()
    student.attach_time_profile(profile)
    assert student.require_time_profile("time-policy:student-a-v1") is profile


def test_no_hardcoded_daily_hours_in_empty_profile() -> None:
    """Forbidden: inventing '2 hours/day' when nothing is declared."""
    profile = TimeProfile(time_policy_id="empty", student_id=STUDENT_A_ID)
    start, end = _horizon()
    windows = expand_availability(profile, horizon_start=start, horizon_end=end)
    assert windows == ()
    assert total_available_minutes(windows) == 0


def test_weekly_rules_and_exceptions_and_fragments() -> None:
    start, end = _horizon()
    profile = TimeProfile(
        time_policy_id="time-policy:a",
        student_id=STUDENT_A_ID,
        weekly_rules=(
            WeeklyRule(weekday=0, start_minute=18 * 60, end_minute=20 * 60),  # Mon 2h
            WeeklyRule(weekday=2, start_minute=19 * 60, end_minute=21 * 60),  # Wed 2h
        ),
        exceptions=(
            TimeException(on_date=date(2026, 8, 17), kind=ExceptionKind.EXAM_DAY),
        ),
        fragment_slots=(
            FragmentSlot(
                start=datetime(2026, 8, 18, 10, 0, tzinfo=UTC),
                end=datetime(2026, 8, 18, 10, 45, tzinfo=UTC),
                label="sat-morning-fragment",
            ),
        ),
        compliance_history=ComplianceHistoryPlaceholder(observed_sessions=0),
    )
    windows = expand_availability(profile, horizon_start=start, horizon_end=end)
    # Monday exam exception removes weekly Mon; Wed weekly + Tue fragment remain.
    assert all(w.start.date() != date(2026, 8, 17) for w in windows)
    assert total_available_minutes(windows) == 120 + 45
    assert profile.to_dict()["compliance_history"]["observed_sessions"] == 0


def test_overlapping_declared_windows_fail() -> None:
    """AC: 重叠失败 — 禁止静默合并."""
    w1 = DeclaredWindow(
        start=datetime(2026, 8, 17, 18, 0, tzinfo=UTC),
        end=datetime(2026, 8, 17, 20, 0, tzinfo=UTC),
        source="weekly",
    )
    w2 = DeclaredWindow(
        start=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
        end=datetime(2026, 8, 17, 21, 0, tzinfo=UTC),
        source="fragment",
    )
    with pytest.raises(TimeWindowConflictError, match="overlapping"):
        assert_no_overlapping_windows([w1, w2])


def test_expand_rejects_overlapping_weekly_and_fragment() -> None:
    start, end = _horizon()
    profile = TimeProfile(
        time_policy_id="overlap",
        student_id=STUDENT_A_ID,
        weekly_rules=(WeeklyRule(weekday=0, start_minute=18 * 60, end_minute=20 * 60),),
        fragment_slots=(
            FragmentSlot(
                start=datetime(2026, 8, 17, 19, 0, tzinfo=UTC),
                end=datetime(2026, 8, 17, 20, 30, tzinfo=UTC),
            ),
        ),
    )
    with pytest.raises(TimeWindowConflictError):
        expand_availability(profile, horizon_start=start, horizon_end=end)
