"""Deterministic audit hashing — DETERMINISTIC_AI_BOUNDARY §3."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

VALIDATOR_VERSION = "ai-validator:v1"
AUDIT_HASH_ALG = "sha256"


def canonical_json(value: object) -> str:
    """Stable serialization for hashing (sorted keys, no whitespace drift)."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_hex(payload: str | bytes) -> str:
    data = payload.encode("utf-8") if isinstance(payload, str) else payload
    return hashlib.sha256(data).hexdigest()


def prompt_hash(prompt: Mapping[str, Any] | str) -> str:
    if isinstance(prompt, str):
        return sha256_hex(prompt)
    return sha256_hex(canonical_json(dict(prompt)))


def output_hash(output: Mapping[str, Any] | str) -> str:
    if isinstance(output, str):
        return sha256_hex(output)
    return sha256_hex(canonical_json(dict(output)))


@dataclass(frozen=True, slots=True)
class AuditFields:
    """Minimum Hybrid audit fields (DETERMINISTIC §3)."""

    command_id: UUID
    actor: str
    model_id: str
    prompt_hash: str
    output_hash: str
    validator_version: str
    twin_version_in: str
    state_diff_snapshot_id: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": str(self.command_id),
            "actor": self.actor,
            "model_id": self.model_id,
            "prompt_hash": self.prompt_hash,
            "output_hash": self.output_hash,
            "validator_version": self.validator_version,
            "twin_version_in": self.twin_version_in,
            "state_diff_snapshot_id": self.state_diff_snapshot_id,
            "hash_alg": AUDIT_HASH_ALG,
        }


REQUIRED_AUDIT_KEYS: frozenset[str] = frozenset(
    {
        "command_id",
        "actor",
        "model_id",
        "prompt_hash",
        "output_hash",
        "validator_version",
        "twin_version_in",
        "state_diff_snapshot_id",
    }
)


def build_audit(
    *,
    command_id: UUID,
    actor: str,
    model_id: str,
    prompt: Mapping[str, Any] | str,
    output: Mapping[str, Any] | str,
    twin_version_in: str,
    state_diff_snapshot_id: str | None,
    validator_version: str = VALIDATOR_VERSION,
) -> AuditFields:
    # DETERMINISTIC §3 lists system/student/reviewer; "ai" allowed as producer actor.
    allowed = {"system", "student", "reviewer", "ai"}
    if actor not in allowed:
        raise ValueError(f"actor must be one of {sorted(allowed)}")
    return AuditFields(
        command_id=command_id,
        actor=actor,
        model_id=model_id,
        prompt_hash=prompt_hash(prompt),
        output_hash=output_hash(output),
        validator_version=validator_version,
        twin_version_in=twin_version_in,
        state_diff_snapshot_id=state_diff_snapshot_id,
    )
