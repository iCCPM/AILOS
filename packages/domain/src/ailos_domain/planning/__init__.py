"""CCPM Planning + Recall (TP-13) — critical chain, buffers, plan, school 48h."""

from ailos_domain.planning.assemble import build_plan_items, to_scheduling_request
from ailos_domain.planning.buffers import (
    allocate_buffers,
    color_from_ratio,
    consumption_ratio,
    requires_replanning,
)
from ailos_domain.planning.chain import (
    QUAD_CHAIN_MIN_PATH,
    assert_chain_covers_min_path,
    build_critical_chain,
    resolve_goal_targets,
)
from ailos_domain.planning.errors import (
    CriticalChainError,
    CyclicPrerequisiteError,
    EmptyCriticalChainError,
    IllegalPlanTransition,
    PlanningError,
    PlanValidationError,
)
from ailos_domain.planning.fixtures import (
    exam_within_48h_occupancy,
    generous_evening_windows,
    tight_window_for_infeasible,
    unmastered_display_mastery_for_quad_path,
)
from ailos_domain.planning.models import (
    BUFFER_ACTION_KINDS,
    DEFAULT_MASTERY_THRESHOLD,
    PLAN_ITEM_KINDS,
    BufferAllocation,
    BufferColor,
    BufferKind,
    CriticalLearningChain,
    ElevateTimeRequest,
    LearningPlan,
    PlanBuffers,
    PlanItem,
    PlanState,
)
from ailos_domain.planning.recall import (
    DueRecallCard,
    list_due_cards,
    list_due_from_mastery_fields,
    recall_suppresses_new_lessons,
)
from ailos_domain.planning.school_priority import (
    EXAM_PRIORITY_HORIZON,
    SchoolPriorityDecision,
    allows_system_new_lesson,
    evaluate_school_priority,
)
from ailos_domain.planning.service import (
    EVENT_CRITICAL_CHAIN_BUILT,
    EVENT_PLAN_ADAPTED,
    EVENT_PLAN_GENERATED,
    PLAN_EVENT_TYPES,
    PlanGenerationResult,
    PlanRegistry,
    PlanService,
    ScheduleInfeasibleAtRiskRule,
)
from ailos_domain.planning.state_machine import (
    allowed_transitions,
    assert_transition,
)
from ailos_domain.planning.validate import (
    assert_chain_present,
    assert_items_subset_of_chain_and_buffers,
    validate_plan_structure,
)

__all__ = [
    "BUFFER_ACTION_KINDS",
    "DEFAULT_MASTERY_THRESHOLD",
    "EVENT_CRITICAL_CHAIN_BUILT",
    "EVENT_PLAN_ADAPTED",
    "EVENT_PLAN_GENERATED",
    "EXAM_PRIORITY_HORIZON",
    "PLAN_EVENT_TYPES",
    "PLAN_ITEM_KINDS",
    "QUAD_CHAIN_MIN_PATH",
    "BufferAllocation",
    "BufferColor",
    "BufferKind",
    "CriticalChainError",
    "CriticalLearningChain",
    "CyclicPrerequisiteError",
    "DueRecallCard",
    "ElevateTimeRequest",
    "EmptyCriticalChainError",
    "IllegalPlanTransition",
    "LearningPlan",
    "PlanBuffers",
    "PlanGenerationResult",
    "PlanItem",
    "PlanRegistry",
    "PlanService",
    "PlanState",
    "PlanValidationError",
    "PlanningError",
    "ScheduleInfeasibleAtRiskRule",
    "SchoolPriorityDecision",
    "allocate_buffers",
    "allowed_transitions",
    "allows_system_new_lesson",
    "assert_chain_covers_min_path",
    "assert_chain_present",
    "assert_items_subset_of_chain_and_buffers",
    "assert_transition",
    "build_critical_chain",
    "build_plan_items",
    "color_from_ratio",
    "consumption_ratio",
    "evaluate_school_priority",
    "exam_within_48h_occupancy",
    "generous_evening_windows",
    "list_due_cards",
    "list_due_from_mastery_fields",
    "recall_suppresses_new_lessons",
    "requires_replanning",
    "resolve_goal_targets",
    "tight_window_for_infeasible",
    "to_scheduling_request",
    "unmastered_display_mastery_for_quad_path",
    "validate_plan_structure",
]
