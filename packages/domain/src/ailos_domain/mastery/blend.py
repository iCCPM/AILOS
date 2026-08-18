"""Versioned mastery blend — OD-MASTERY-BLEND / DATA_EVIDENCE §4 (display only).

``mastery-blend:v1`` pins every constant used by the read model and by the
TP-09 heuristics that feed ``transfer_readiness`` / ``confidence_of_estimate``.

Authority:
- display_mastery weights: OD-MASTERY-BLEND + DATA_EVIDENCE_STATE_MODEL §4
- confidence / transfer heuristics: pinned here (no prior doc formula; must not drift)

Forbidden:
- writing ``display_mastery`` back into mastery_state as BKT/FSRS truth
- naming the scalar ``mastery_percent`` (SCHEMA §5 ban)
- using completion rate as the UI primary metric (T-P3)
"""

from __future__ import annotations

from collections.abc import Mapping

# --- version id (must appear on every Snapshot + read view) ---
BLEND_FORMULA_VERSION = "mastery-blend:v1"

# --- OD-MASTERY-BLEND display weights (sum = 1.0) ---
W_P_KNOW = 0.45
W_RETRIEVABILITY = 0.35
W_TRANSFER_READINESS = 0.20

# --- confidence_of_estimate: n / (n + PSEUDOCOUNT); n=0 → 0 ---
CONFIDENCE_PSEUDOCOUNT = 5

# --- TransferCorrect readiness bump: max(prev, min(1, BASE + PER_OBS * n)) ---
TRANSFER_READINESS_BASE = 0.5
TRANSFER_READINESS_PER_OBS = 0.1

# --- evidence_insufficient when observation_count < this (STATE_MACHINES threshold view) ---
MIN_OBSERVATIONS_FOR_SUFFICIENT_EVIDENCE = 3

# --- L2 rollup (read-only): unweighted mean of leaf display_mastery ---
# Rationale: SCHEMA §5 — L2 is a display rollup, not a BKT attachment when L4
# exists. Equal weight avoids inventing unapproved exam/time weights (those
# belong to Planning/CCPM). Never treat the rollup as steppable state.
L2_ROLLUP_METHOD = "mean_of_leaf_display_mastery"


def blend_params_snapshot() -> dict[str, object]:
    """Frozen parameter sheet for tests / gate reports."""
    return {
        "blend_formula_version": BLEND_FORMULA_VERSION,
        "w_p_know": W_P_KNOW,
        "w_retrievability": W_RETRIEVABILITY,
        "w_transfer_readiness": W_TRANSFER_READINESS,
        "confidence_pseudocount": CONFIDENCE_PSEUDOCOUNT,
        "transfer_readiness_base": TRANSFER_READINESS_BASE,
        "transfer_readiness_per_obs": TRANSFER_READINESS_PER_OBS,
        "min_observations_for_sufficient_evidence": MIN_OBSERVATIONS_FOR_SUFFICIENT_EVIDENCE,
        "l2_rollup_method": L2_ROLLUP_METHOD,
    }


def display_mastery(
    *,
    p_know: float,
    retrievability: float,
    transfer_readiness: float,
) -> float:
    """Compute display scalar. Not storage truth; not a BKT/FSRS input."""
    for name, value in (
        ("p_know", p_know),
        ("retrievability", retrievability),
        ("transfer_readiness", transfer_readiness),
    ):
        if not (0.0 <= value <= 1.0):
            raise ValueError(f"{name} must be in [0, 1], got {value!r}")
    return (
        W_P_KNOW * p_know
        + W_RETRIEVABILITY * retrievability
        + W_TRANSFER_READINESS * transfer_readiness
    )


def evidence_insufficient(observation_count: int) -> bool:
    if observation_count < 0:
        raise ValueError("observation_count must be >= 0")
    return observation_count < MIN_OBSERVATIONS_FOR_SUFFICIENT_EVIDENCE


def confidence_from_observations(observation_count: int) -> float:
    """Sample-size confidence using pinned pseudocount (mastery-blend:v1)."""
    if observation_count < 0:
        raise ValueError("observation_count must be >= 0")
    if observation_count == 0:
        return 0.0
    return observation_count / (observation_count + float(CONFIDENCE_PSEUDOCOUNT))


def transfer_readiness_after_transfer_correct(
    previous: float, *, observation_count: int
) -> float:
    """Deterministic bump on TransferCorrect — constants from mastery-blend:v1."""
    bumped = TRANSFER_READINESS_BASE + TRANSFER_READINESS_PER_OBS * observation_count
    return max(previous, min(1.0, bumped))


def assert_no_forbidden_display_keys(payload: Mapping[str, object]) -> None:
    forbidden = {"mastery_percent", "mastery", "completed_rate", "completion_rate"}
    bad = forbidden.intersection(payload)
    if bad:
        raise ValueError(f"forbidden mastery display keys: {sorted(bad)}")
