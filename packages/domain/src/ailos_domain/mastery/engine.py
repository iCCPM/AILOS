"""Standard 4-parameter BKT update — DETERMINISTIC_AI_BOUNDARY §1.1 (bkt:v1).

Authority: Corbett–Anderson update (posterior then learn). Fixed parameters only;
pyBKT EM fitting is out of scope for online P1 updates (approved alternative:
「标准 4 参数实现 + 固定参数版本」).
Forbidden: assigning raw accuracy / completion rate to ``p_know``.
"""

from __future__ import annotations

from ailos_domain.mastery.blend import confidence_from_observations
from ailos_domain.mastery.models import DEFAULT_BKT_PARAMS, BktParams

__all__ = [
    "bkt_update",
    "confidence_from_observations",
    "p_solve",
]


def p_solve(p_know: float, params: BktParams = DEFAULT_BKT_PARAMS) -> float:
    """P(correct | current knowledge) prediction."""
    return p_know * (1.0 - params.p_slip) + (1.0 - p_know) * params.p_guess


def bkt_update(
    p_know: float,
    *,
    observed_correct: bool,
    params: BktParams = DEFAULT_BKT_PARAMS,
) -> float:
    """One deterministic BKT step: Bayes posterior, then learning transition."""
    if not (0.0 <= p_know <= 1.0):
        raise ValueError(f"p_know must be in [0, 1], got {p_know!r}")
    p_s = params.p_slip
    p_g = params.p_guess
    p_t = params.p_learn
    if observed_correct:
        numerator = p_know * (1.0 - p_s)
        denominator = numerator + (1.0 - p_know) * p_g
    else:
        numerator = p_know * p_s
        denominator = numerator + (1.0 - p_know) * (1.0 - p_g)
    if denominator <= 0.0:
        raise ValueError("BKT posterior denominator is non-positive; check parameters")
    posterior = numerator / denominator
    return posterior + (1.0 - posterior) * p_t
