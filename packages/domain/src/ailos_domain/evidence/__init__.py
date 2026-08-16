"""Evidence pipeline — state machine, weight table, Mastery gate (T-P4).

Events go through TP-03 envelope + append-only store only.
"""

from ailos_domain.evidence.mastery_gate import (
    MasteryUpdateForbiddenError,
    assert_may_update_mastery,
    assert_may_update_mastery_competency,
)
from ailos_domain.evidence.models import (
    Evidence,
    EvidenceError,
    EvidenceStatus,
    build_evidence,
)
from ailos_domain.evidence.pipeline import (
    EvidencePipeline,
    EvidencePipelineError,
    EvidenceRegistry,
    propose_time_on_task_is_zero_weight,
)
from ailos_domain.evidence.state_machine import (
    IllegalEvidenceTransition,
    allowed_targets,
    assert_transition,
)
from ailos_domain.evidence.weights import (
    DEFAULT_POLARITY,
    EVIDENCE_WEIGHTS_V1,
    WEIGHT_TABLE_VERSION,
    EvidenceType,
    UnknownEvidenceTypeError,
    default_polarity,
    lookup_weight,
    weight_table_snapshot,
)

__all__ = [
    "DEFAULT_POLARITY",
    "EVIDENCE_WEIGHTS_V1",
    "WEIGHT_TABLE_VERSION",
    "Evidence",
    "EvidenceError",
    "EvidencePipeline",
    "EvidencePipelineError",
    "EvidenceRegistry",
    "EvidenceStatus",
    "EvidenceType",
    "IllegalEvidenceTransition",
    "MasteryUpdateForbiddenError",
    "UnknownEvidenceTypeError",
    "allowed_targets",
    "assert_may_update_mastery",
    "assert_may_update_mastery_competency",
    "assert_transition",
    "build_evidence",
    "default_polarity",
    "lookup_weight",
    "propose_time_on_task_is_zero_weight",
    "weight_table_snapshot",
]
