"""Emotion Layer minimal — emotion-rule:v1 + Planning load reduction (TP-24).

Authority: Twin v2 Emotion Layer + DETERMINISTIC_AI_BOUNDARY.
AI never UPDATEs five dims directly; hybrid_commit requires behavior evidence.
Deep affect: architecture placeholder only (Phase 2+).
"""

from ailos_domain.emotion.behavior_bridge import (
    apply_behavior_from_upstream,
    signals_from_attempts,
    signals_from_mistake_created,
    signals_from_session_end,
    signals_from_task_completed,
)
from ailos_domain.emotion.deep_affect import DeepAffectPlaceholder, DeepAffectPort
from ailos_domain.emotion.errors import (
    DeepAffectNotImplemented,
    EmotionError,
    EmotionProposalRejected,
)
from ailos_domain.emotion.load_reduction import (
    LoadReductionPolicy,
    evaluate_load_reduction,
    hard_l4_ids_from_graph,
    hard_l4_ids_from_points,
    scale_minutes,
)
from ailos_domain.emotion.models import (
    DECAY_FACTOR,
    EMOTION_DIMS,
    EMOTION_RULE_VERSION,
    HARD_L4_DIFFICULTY,
    LOAD_REDUCTION_SESSION_SCALE,
    NEUTRAL,
    PLANNING_LOAD_THRESHOLD,
    SIGNAL_DELTAS,
    SOURCE_HYBRID,
    SOURCE_RULE,
    BehaviorSignal,
    EmotionRegistry,
    EmotionState,
    clamp01,
    decay_toward_neutral,
    initial_emotion_state,
)
from ailos_domain.emotion.rules import (
    apply_decay_once,
    apply_signal_deltas,
    blend_hybrid,
    extract_proposal_dims,
    normalize_behavior_event_ids,
    parse_behavior_signal,
)
from ailos_domain.emotion.service import (
    EVENT_EMOTION_STATE_UPDATED,
    EmotionService,
    EmotionUpdateResult,
)

__all__ = [
    "DECAY_FACTOR",
    "EMOTION_DIMS",
    "EMOTION_RULE_VERSION",
    "EVENT_EMOTION_STATE_UPDATED",
    "HARD_L4_DIFFICULTY",
    "LOAD_REDUCTION_SESSION_SCALE",
    "NEUTRAL",
    "PLANNING_LOAD_THRESHOLD",
    "SIGNAL_DELTAS",
    "SOURCE_HYBRID",
    "SOURCE_RULE",
    "BehaviorSignal",
    "DeepAffectNotImplemented",
    "DeepAffectPlaceholder",
    "DeepAffectPort",
    "EmotionError",
    "EmotionProposalRejected",
    "EmotionRegistry",
    "EmotionService",
    "EmotionState",
    "EmotionUpdateResult",
    "LoadReductionPolicy",
    "apply_behavior_from_upstream",
    "apply_decay_once",
    "apply_signal_deltas",
    "blend_hybrid",
    "clamp01",
    "decay_toward_neutral",
    "evaluate_load_reduction",
    "extract_proposal_dims",
    "hard_l4_ids_from_graph",
    "hard_l4_ids_from_points",
    "initial_emotion_state",
    "normalize_behavior_event_ids",
    "parse_behavior_signal",
    "scale_minutes",
    "signals_from_attempts",
    "signals_from_mistake_created",
    "signals_from_session_end",
    "signals_from_task_completed",
]
