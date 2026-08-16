"""Assessment aggregate — state machine, deterministic grading, scaffold Evidence (TP-15)."""

from ailos_domain.assessment.errors import (
    AssessmentError,
    AssessmentGradingError,
    IllegalAssessmentTransition,
    ScaffoldPolicyError,
)
from ailos_domain.assessment.grading import (
    GradedAttempt,
    build_attempt,
    classify_evidence_type,
    grade_objective_response,
    is_careless_error,
    levenshtein,
    normalize_answer,
)
from ailos_domain.assessment.models import (
    CARELESS_RULE_VERSION,
    DEFAULT_SUMMATIVE_ALLOWED_SCAFFOLD,
    SUMMATIVE_SCAFFOLD_VIOLATION_FACTOR,
    Assessment,
    AssessmentItem,
    AssessmentPurpose,
    AssessmentRegistry,
    AssessmentState,
    ItemKind,
    QuestionAttempt,
    default_allowed_scaffold,
)
from ailos_domain.assessment.service import (
    ASSESSMENT_EVENT_TYPES,
    EVENT_ASSESSMENT_COMPLETED,
    EVENT_ASSESSMENT_STARTED,
    EVENT_ASSESSMENT_SUBMITTED,
    AssessmentService,
)
from ailos_domain.assessment.state_machine import (
    allowed_targets,
    allowed_transitions,
    assert_transition,
)

__all__ = [
    "ASSESSMENT_EVENT_TYPES",
    "CARELESS_RULE_VERSION",
    "DEFAULT_SUMMATIVE_ALLOWED_SCAFFOLD",
    "EVENT_ASSESSMENT_COMPLETED",
    "EVENT_ASSESSMENT_STARTED",
    "EVENT_ASSESSMENT_SUBMITTED",
    "SUMMATIVE_SCAFFOLD_VIOLATION_FACTOR",
    "Assessment",
    "AssessmentError",
    "AssessmentGradingError",
    "AssessmentItem",
    "AssessmentPurpose",
    "AssessmentRegistry",
    "AssessmentService",
    "AssessmentState",
    "GradedAttempt",
    "IllegalAssessmentTransition",
    "ItemKind",
    "QuestionAttempt",
    "ScaffoldPolicyError",
    "allowed_targets",
    "allowed_transitions",
    "assert_transition",
    "build_attempt",
    "classify_evidence_type",
    "default_allowed_scaffold",
    "grade_objective_response",
    "is_careless_error",
    "levenshtein",
    "normalize_answer",
]
