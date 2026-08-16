"""Architecture enforcement helpers — AI must not call domain write APIs (铁律 2).

Extends TP-06 import-boundary style: scan ``ailos_domain.ai`` sources for forbidden
imports of Mastery / Evidence-commit / Goal / Plan / Mistake / Constraint writers.
"""

from __future__ import annotations

from pathlib import Path

AI_SRC = Path(__file__).resolve().parent

# Forbidden: AI orchestrator importing domain write surfaces.
# Read-only KnowledgeGraph / EventEnvelope / store.append for AI events are allowed.
FORBIDDEN_IMPORT_SNIPPETS: tuple[str, ...] = (
    "ailos_domain.mastery.service",
    "ailos_domain.mastery.bkt",
    "from ailos_domain.mastery import apply_observation",
    "apply_observation_from_evidence",
    "ailos_domain.evidence.pipeline",
    "from ailos_domain.evidence",
    "EvidencePipeline",
    "assert_may_update_mastery",
    "ailos_domain.goal.service",
    "ailos_domain.forgetting.service",
    "ailos_domain.planning.service",
    "ailos_domain.mistake.service",
    "ailos_domain.constraint.engine",
    "ailos_domain.assessment.service",
    "ailos_domain.learning.service",
    "ailos_domain.emotion.service",
    "EmotionService",
    "score_constraints",
    "identify_drum",
)


def iter_ai_py_files(root: Path | None = None) -> list[Path]:
    base = root or AI_SRC
    return sorted(
        p
        for p in base.rglob("*.py")
        if p.is_file() and p.name != "architecture.py"
    )


def scan_ai_forbidden_imports(root: Path | None = None) -> list[str]:
    """Return violation lines ``rel:lineno: text``. Empty list = clean."""
    violations: list[str] = []
    base = root or AI_SRC
    for path in iter_ai_py_files(base):
        text = path.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            for snippet in FORBIDDEN_IMPORT_SNIPPETS:
                if snippet in line:
                    rel = path.relative_to(base.parent)
                    violations.append(f"{rel}:{i}: {stripped}")
                    break
    return violations
