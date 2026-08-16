"""Subject domain vocabulary (Amendment 002 A1).

Subjects are always modelable; enablement is student configuration only.
"""

from __future__ import annotations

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
