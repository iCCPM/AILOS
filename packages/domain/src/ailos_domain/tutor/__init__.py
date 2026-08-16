"""Teacher + Examiner + Companion MVP (TP-19 / TP-22 / T-P5).

Teaching never raises Mastery. Examiner prefers Content Engine published
QuestionProjection; AI drafts park only. PublishedQuestionBank abolished.
"""

from ailos_domain.content.phase1_bank import (
    new_phase1_content_store,
    seed_phase1_published_questions,
)
from ailos_domain.content.selector import ItemSelector
from ailos_domain.tutor.architecture import scan_tutor_forbidden_imports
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
    "CompanionReply",
    "CompanionService",
    "ExaminerError",
    "ExaminerResult",
    "ExaminerService",
    "ItemSelector",
    "QuestionBankError",
    "TeacherService",
    "TeachingError",
    "TeachingResult",
    "TutorError",
    "new_phase1_content_store",
    "scan_tutor_forbidden_imports",
    "seed_phase1_published_questions",
]
