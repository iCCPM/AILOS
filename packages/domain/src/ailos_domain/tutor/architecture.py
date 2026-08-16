"""Architecture scan — tutor package must not import domain write APIs."""

from __future__ import annotations

from pathlib import Path

from ailos_domain.ai.architecture import FORBIDDEN_IMPORT_SNIPPETS

TUTOR_SRC = Path(__file__).resolve().parent


def scan_tutor_forbidden_imports(root: Path | None = None) -> list[str]:
    """Return violation lines. Empty = clean (same ban-list as AI package)."""
    violations: list[str] = []
    base = root or TUTOR_SRC
    for path in sorted(p for p in base.rglob("*.py") if p.is_file()):
        if path.name == "architecture.py":
            continue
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
