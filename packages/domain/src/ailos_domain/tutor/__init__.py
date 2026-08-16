"""Teacher + Examiner + Companion MVP (TP-19 / T-P5).

Teaching never raises Mastery. Examiner prefers published bank; AI drafts park only.
"""

from ailos_domain.tutor.architecture import scan_tutor_forbidden_imports
from ailos_domain.tutor.bank import (
    QUESTION_STATUS_PUBLISHED,
    PublishedQuestion,
    PublishedQuestionBank,
    load_phase1_question_bank,
)
from ailos_domain.tutor.companion import CompanionService
from ailos_domain.tutor.errors import (
    ExaminerError,
    QuestionBankError,
    TeachingError,
    TutorError,
)
from ailos_domain.tutor.examiner import ExaminerService
from ailos_domain.tutor.models import CompanionReply, ExaminerResult, TeachingResult
from ailos_domain.tutor.teacher import TeacherService

__all__ = [
    "QUESTION_STATUS_PUBLISHED",
    "CompanionReply",
    "CompanionService",
    "ExaminerError",
    "ExaminerResult",
    "ExaminerService",
    "PublishedQuestion",
    "PublishedQuestionBank",
    "QuestionBankError",
    "TeacherService",
    "TeachingError",
    "TeachingResult",
    "TutorError",
    "load_phase1_question_bank",
    "scan_tutor_forbidden_imports",
]
