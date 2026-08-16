"""Teacher + Examiner MVP errors (TP-19 / T-P5)."""

from __future__ import annotations


class TutorError(ValueError):
    """Teacher / Examiner lifecycle or validation failure."""


class TeachingError(TutorError):
    """Text / image teaching refused or disputed."""


class ExaminerError(TutorError):
    """Question selection / draft failure."""


class QuestionBankError(TutorError):
    """Published bank integrity failure."""
