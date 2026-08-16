"""School Context errors."""

from __future__ import annotations


class SchoolError(ValueError):
    """Base School Context error."""


class ClassScheduleSyncNotImplemented(SchoolError):
    """Official class schedule sync is architecture placeholder only (TP-23)."""
