"""T-W1 / TP-06: domain package must not depend on Interface (apps.web)."""

from __future__ import annotations

from pathlib import Path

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
