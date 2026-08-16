"""Emotion Layer errors (TP-24)."""


class EmotionError(ValueError):
    """Base emotion domain error."""


class EmotionProposalRejected(EmotionError):
    """AI EmotionProposal refused — no behavior evidence or invalid payload."""


class DeepAffectNotImplemented(EmotionError):
    """Deep affect computation is architecture-only in Phase 1 (Phase 2+)."""
