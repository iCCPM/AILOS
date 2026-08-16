"""Command dispatch — accept Interface envelopes; no domain writes in TP-06.

Known ``command_type`` values align with ``packages/contracts`` commands.ts.
Handlers intentionally do not mutate Mastery / Evidence / Goal / Plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

# Contract command_type literals (packages/contracts/src/commands.ts).
KNOWN_COMMAND_TYPES: frozenset[str] = frozenset(
    {
        "StartNextAction",
        "OpenMistake",
        "SendCompanionMessage",
    }
)

REQUIRED_FIELDS: dict[str, frozenset[str]] = {
    "StartNextAction": frozenset({"command_type", "student_id", "plan_item_id"}),
    "OpenMistake": frozenset({"command_type", "student_id", "mistake_id"}),
    "SendCompanionMessage": frozenset({"command_type", "student_id", "text"}),
}


class CommandRejected(ValueError):
    """Envelope failed boundary validation (unknown type or missing fields)."""


class CommandNotImplementedError(RuntimeError):
    """Command type is recognized but business handler belongs to a later TP."""


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Application acknowledgement — never a domain write receipt in TP-06."""

    status: str
    command_type: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "status": self.status,
            "command_type": self.command_type,
            "detail": self.detail,
        }


def dispatch_command(payload: Mapping[str, Any]) -> CommandResult:
    """Validate Command envelope then refuse business side-effects.

    Returns ``rejected`` path via exceptions; successful validation yields
    ``not_implemented`` so Interface can prove the bus exists without writes.
    """
    if not isinstance(payload, Mapping):
        raise CommandRejected("command payload must be a mapping")
    command_type = payload.get("command_type")
    if not isinstance(command_type, str) or not command_type:
        raise CommandRejected("command_type is required")
    if command_type not in KNOWN_COMMAND_TYPES:
        raise CommandRejected(f"unknown command_type {command_type!r}")
    required = REQUIRED_FIELDS[command_type]
    missing = sorted(f for f in required if f not in payload)
    if missing:
        raise CommandRejected(f"missing fields for {command_type}: {missing}")
    # TP-06 boundary only — no Mastery / Evidence / Plan mutation.
    raise CommandNotImplementedError(
        f"{command_type} accepted at application boundary; "
        "business handler deferred to a later TP"
    )
