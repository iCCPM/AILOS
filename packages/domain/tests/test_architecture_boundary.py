"""T-W1 / TP-06: domain package must not depend on Interface (apps.web).

TP-18 extends: AI package must not import domain write APIs (铁律 2).
"""

from __future__ import annotations

from pathlib import Path

from ailos_domain.ai.architecture import scan_ai_forbidden_imports
from ailos_domain.tutor.architecture import scan_tutor_forbidden_imports

DOMAIN_SRC = Path(__file__).resolve().parents[1] / "src" / "ailos_domain"

FORBIDDEN_SNIPPETS = (
    "import apps.web",
    "from apps.web",
    "import ailos_web",
    "from ailos_web",
)


def _iter_py_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if p.is_file())


def test_domain_sources_do_not_import_web_interface() -> None:
    files = _iter_py_files(DOMAIN_SRC)
    assert files
    violations: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            for snippet in FORBIDDEN_SNIPPETS:
                if snippet in line:
                    rel = path.relative_to(DOMAIN_SRC.parent)
                    violations.append(f"{rel}:{i}: {stripped}")
    assert violations == []


def test_ai_package_must_not_import_domain_writers() -> None:
    """T-P5 / TP-18: AI Orchestrator cannot call Mastery/Evidence/Goal writers."""
    violations = scan_ai_forbidden_imports()
    assert violations == [], f"AI→domain write imports forbidden: {violations}"


def test_tutor_package_must_not_import_domain_writers() -> None:
    """T-P5 / TP-19: Teacher/Examiner cannot call Mastery/Evidence writers."""
    violations = scan_tutor_forbidden_imports()
    assert violations == [], f"tutor→domain write imports forbidden: {violations}"
