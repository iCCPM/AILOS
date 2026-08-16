"""Map answer / mistake / session upstream events → emotion-rule signals (TP-20).

Upstream callers pass an optional EmotionService; when wired, ApplyEmotionBehavior
runs automatically — no manual Command required. AI never writes dims (铁律 8).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING
from uuid import UUID

from ailos_domain.emotion.models import BehaviorSignal
from ailos_domain.emotion.service import EmotionService, EmotionUpdateResult

if TYPE_CHECKING:
    from ailos_domain.assessment.models import QuestionAttempt
    from ailos_domain.learning.models import TaskType

# Twin v2 Emotion Layer — ultra-short session threshold (minutes).
ULTRA_SHORT_SESSION_MINUTES = 3.0
# High hint still wrong (frustration path).
HIGH_HINT_LEVEL = 2
# Streak length for consecutive failure / independent correct.
STREAK_LEN = 2


def signals_from_attempts(attempts: Sequence[QuestionAttempt]) -> list[BehaviorSignal]:
    """Infer behavior signals from graded attempts (作答事件)."""
    if not attempts:
        return []
    signals: list[BehaviorSignal] = []
    last = attempts[-1]
    if last.is_correct is False:
        if last.hint_level >= HIGH_HINT_LEVEL:
            signals.append(BehaviorSignal.HIGH_HINT_STILL_WRONG)
        # Trailing incorrect streak
        fail_run = 0
        for a in reversed(attempts):
            if a.is_correct is False:
                fail_run += 1
            else:
                break
        if fail_run >= STREAK_LEN:
            signals.append(BehaviorSignal.CONSECUTIVE_FAILURE)
        elif BehaviorSignal.HIGH_HINT_STILL_WRONG not in signals:
            # Single failure still feeds frustration path via consecutive_failure×1
            # when no high-hint signal — one wrong is enough evidence for a mild bump.
            signals.append(BehaviorSignal.CONSECUTIVE_FAILURE)
    elif last.is_correct is True and last.hint_level == 0:
        correct_run = 0
        for a in reversed(attempts):
            if a.is_correct is True and a.hint_level == 0:
                correct_run += 1
            else:
                break
        if correct_run >= STREAK_LEN:
            signals.append(BehaviorSignal.INDEPENDENT_CORRECT_STREAK)
    return signals


def signals_from_session_end(duration_minutes: float | None) -> list[BehaviorSignal]:
    """Infer boredom from ultra-short closed sessions."""
    if duration_minutes is None:
        return []
    if float(duration_minutes) < ULTRA_SHORT_SESSION_MINUTES:
        return [BehaviorSignal.ULTRA_SHORT_SESSION]
    return []


def signals_from_task_completed(task_type: TaskType | str) -> list[BehaviorSignal]:
    """Chain / new-task completion → engagement (链上任务完成)."""
    raw = task_type.value if hasattr(task_type, "value") else str(task_type)
    if raw in {"New", "Transfer", "Recall", "Reassessment", "MistakeReview"}:
        return [BehaviorSignal.CHAIN_TASK_COMPLETED]
    return []


def signals_from_mistake_created() -> list[BehaviorSignal]:
    """MistakeCreated is a failure observation → frustration path."""
    return [BehaviorSignal.CONSECUTIVE_FAILURE]


def apply_behavior_from_upstream(
    emotion: EmotionService | None,
    student_id: UUID,
    *,
    signals: Sequence[BehaviorSignal | str],
    behavior_event_ids: Sequence[str | UUID],
) -> EmotionUpdateResult | None:
    """Call EmotionService.apply_behavior when service + signals are present."""
    if emotion is None:
        return None
    parsed = [s for s in signals if s]
    if not parsed or not behavior_event_ids:
        return None
    return emotion.apply_behavior(
        student_id,
        signals=parsed,
        behavior_event_ids=behavior_event_ids,
    )
