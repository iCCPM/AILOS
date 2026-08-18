"""Deep affect computation — architecture placeholder only (Phase 2+).

TP-24: interface stub; no physiological / multimodal fusion implementation.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from ailos_domain.emotion.errors import DeepAffectNotImplemented


class DeepAffectPort(Protocol):
    """[仅架构占位] Phase 2+ multimodal affect — must not be called in Phase 1."""

    def compute_features(
        self,
        *,
        student_id: str,
        physiological: Mapping[str, Any] | None = None,
        multimodal: Mapping[str, Any] | None = None,
    ) -> Mapping[str, float]:
        """Would return fused affect features — forbidden in P1."""
        ...


class DeepAffectPlaceholder:
    """Concrete stub that always refuses — keeps import graph honest."""

    def compute_features(
        self,
        *,
        student_id: str,
        physiological: Mapping[str, Any] | None = None,
        multimodal: Mapping[str, Any] | None = None,
    ) -> Mapping[str, float]:
        del student_id, physiological, multimodal
        raise DeepAffectNotImplemented(
            "deep affect computation is Phase 2+ architecture placeholder only"
        )
