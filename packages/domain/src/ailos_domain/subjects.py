"""Subject domain vocabulary (Amendment 002 A1).

Subjects are always modelable; enablement is student configuration only.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Subject(StrEnum):
    """Domain-capable subjects — not a product enablement list."""

    MATHEMATICS = "Mathematics"
    CHINESE = "Chinese"
    ENGLISH = "English"
    PHYSICS = "Physics"
    CHEMISTRY = "Chemistry"


class Stage(StrEnum):
    JUNIOR_7_9 = "junior_7_9"
    SENIOR_10_12 = "senior_10_12"


class TargetExam(StrEnum):
    SHENZHEN_ZHONGKAO = "shenzhen_zhongkao"
    GUANGDONG_GAOKAO = "guangdong_gaokao"


# Phase 1 product pack id (configuration value, not a domain ban).
CONTENT_PACK_SZ_JUNIOR_MATH = "sz_junior_math"

# Published content packs available for student_profile.content_packs_enabled.
PUBLISHED_CONTENT_PACKS: frozenset[str] = frozenset({CONTENT_PACK_SZ_JUNIOR_MATH})


@dataclass(frozen=True, slots=True)
class StudentProfileValidationError(ValueError):
    """Illegal enum value(s) for student_profile fields (TP-36)."""

    field: str
    illegal_values: tuple[str, ...]

    def __str__(self) -> str:  # pragma: no cover - exercised via str(exc)
        bad = ", ".join(repr(v) for v in self.illegal_values)
        return f"invalid student_profile field={self.field} illegal_values=[{bad}]"


def published_content_packs() -> frozenset[str]:
    """Content packs currently published for enablement (Phase 1: sz_junior_math)."""
    return PUBLISHED_CONTENT_PACKS


def subject_values() -> frozenset[str]:
    return frozenset(s.value for s in Subject)


def stage_values() -> frozenset[str]:
    return frozenset(s.value for s in Stage)


def target_exam_values() -> frozenset[str]:
    return frozenset(e.value for e in TargetExam)


def validate_student_profile_enums(
    *,
    enabled_subjects: Iterable[str] | None = None,
    target_exam: str | None = None,
    stage: str | None = None,
    content_packs_enabled: Iterable[str] | None = None,
) -> None:
    """Hard-validate profile enum fields; raise StudentProfileValidationError.

    Only checks fields that are provided (not None). Empty enabled_subjects /
    content_packs_enabled are allowed (student B fixture).
    """
    if enabled_subjects is not None:
        subjects = [str(s) for s in enabled_subjects]
        allowed = subject_values()
        illegal = tuple(sorted({s for s in subjects if s not in allowed}))
        if illegal:
            raise StudentProfileValidationError("enabled_subjects", illegal)

    if target_exam is not None:
        exam = str(target_exam)
        if exam not in target_exam_values():
            raise StudentProfileValidationError("target_exam", (exam,))

    if stage is not None:
        st = str(stage)
        if st not in stage_values():
            raise StudentProfileValidationError("stage", (st,))

    if content_packs_enabled is not None:
        packs = [str(p) for p in content_packs_enabled]
        allowed = published_content_packs()
        illegal = tuple(sorted({p for p in packs if p not in allowed}))
        if illegal:
            raise StudentProfileValidationError("content_packs_enabled", illegal)
