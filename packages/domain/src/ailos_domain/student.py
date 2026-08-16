"""Student aggregate — learning subject; profile holds enablement config (A1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.identity import Account
from ailos_domain.subjects import Subject


class StudentStatus(StrEnum):
    REGISTERED = "registered"
    ACTIVE = "active"
    ARCHIVED = "archived"


class SubjectNotEnabledError(ValueError):
    """Raised when a Goal/task would use a subject outside enabled_subjects."""


@dataclass(frozen=True, slots=True)
class StudentProfile:
    """Product configuration — authority: DATABASE_SCHEMA §9 / DOMAIN_MODEL §2.1."""

    enabled_subjects: frozenset[str]
    target_exam: str
    stage: str
    content_packs_enabled: frozenset[str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "enabled_subjects", frozenset(self.enabled_subjects))
        object.__setattr__(
            self, "content_packs_enabled", frozenset(self.content_packs_enabled)
        )


class UnknownTimePolicyError(ValueError):
    """Raised when goal.time_policy_ref does not resolve to a Student TimeProfile."""


@dataclass(slots=True)
class Student:
    """Learning aggregate root. Account ≠ Student."""

    student_id: UUID
    account_id: UUID
    profile: StudentProfile
    status: StudentStatus = StudentStatus.REGISTERED
    # Explicit empty mastery on register — "注册不写掌握".
    mastery_records: tuple[Any, ...] = field(default_factory=tuple)
    # DOMAIN_MODEL §4 — TimeProfile VOs; goal.time_policy_ref → time_policy_id.
    time_profiles: tuple[Any, ...] = field(default_factory=tuple)

    @property
    def enabled_subjects(self) -> frozenset[str]:
        return self.profile.enabled_subjects

    @property
    def target_exam(self) -> str:
        return self.profile.target_exam

    @property
    def stage(self) -> str:
        return self.profile.stage

    @property
    def content_packs_enabled(self) -> frozenset[str]:
        return self.profile.content_packs_enabled

    def subject_enabled(self, subject: str | Subject) -> bool:
        value = subject.value if isinstance(subject, Subject) else subject
        return value in self.profile.enabled_subjects

    def can_activate_goal_for_subject(self, subject: str | Subject) -> bool:
        """Goal activation requires subject ∈ enabled_subjects (A1 / T-SCP1)."""
        return self.subject_enabled(subject)

    def assert_can_activate_goal_for_subject(self, subject: str | Subject) -> None:
        if not self.can_activate_goal_for_subject(subject):
            value = subject.value if isinstance(subject, Subject) else subject
            raise SubjectNotEnabledError(
                f"subject {value!r} is not in enabled_subjects={sorted(self.enabled_subjects)}"
            )

    def to_profile_dict(self) -> dict[str, object]:
        """Shape aligned with DATABASE_SCHEMA §9 / contracts StudentProfile."""
        return {
            "student_id": str(self.student_id),
            "enabled_subjects": sorted(self.profile.enabled_subjects),
            "target_exam": self.profile.target_exam,
            "stage": self.profile.stage,
            "content_packs_enabled": sorted(self.profile.content_packs_enabled),
        }

    def attach_time_profile(self, profile: Any) -> None:
        """Attach / replace a TimeProfile keyed by time_policy_id (== time_policy_ref)."""
        from ailos_domain.time.profile import TimeProfile

        if not isinstance(profile, TimeProfile):
            raise TypeError("profile must be a TimeProfile value object")
        if profile.student_id != self.student_id:
            raise ValueError("TimeProfile.student_id must match Student.student_id")
        others = tuple(
            p
            for p in self.time_profiles
            if getattr(p, "time_policy_id", None) != profile.time_policy_id
        )
        self.time_profiles = others + (profile,)

    def get_time_profile(self, time_policy_ref: str) -> Any | None:
        for profile in self.time_profiles:
            if getattr(profile, "time_policy_ref", None) == time_policy_ref:
                return profile
        return None

    def require_time_profile(self, time_policy_ref: str) -> Any:
        profile = self.get_time_profile(time_policy_ref)
        if profile is None:
            raise UnknownTimePolicyError(
                f"unknown time_policy_ref {time_policy_ref!r}"
            )
        return profile


@dataclass(frozen=True, slots=True)
class RegistrationResult:
    """Outcome of linking Account → Student. Never seeds mastery."""

    account: Account
    student: Student

    @property
    def mastery_written(self) -> bool:
        return len(self.student.mastery_records) > 0


def register_student(
    account: Account,
    profile: StudentProfile,
    *,
    student_id: UUID | None = None,
) -> RegistrationResult:
    """Create Student from Account. Registration must not write mastery."""
    student = Student(
        student_id=student_id or uuid4(),
        account_id=account.account_id,
        profile=profile,
        status=StudentStatus.REGISTERED,
        mastery_records=(),
    )
    return RegistrationResult(account=account, student=student)
