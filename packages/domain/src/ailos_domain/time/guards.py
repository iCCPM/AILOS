"""CCPM §5 禁区 — architecture enforcement helpers for OR-Tools scheduling."""

from __future__ import annotations

from pathlib import Path

from ailos_domain.time.schedule import FORBIDDEN_FILLER_KINDS
from ailos_domain.time.solver import FORBIDDEN_OBJECTIVE, OBJECTIVE_POLICY, ORTOOLS_ROLE

TIME_PACKAGE_DIR = Path(__file__).resolve().parent

# Source patterns that must not appear in the time/solver package.
FORBIDDEN_SOURCE_SNIPPETS: tuple[str, ...] = (
    "Maximize(",  # CP-SAT maximize — completion-max is banned
    "maximize_completion",
    "select_knowledge",
    "pick_knowledge",
    "choose_knowledge_point",
    "fill_gap_with",
    "MiscPractice",
)


def scan_time_package_for_forbidden_snippets() -> list[str]:
    """Return 'path:line: text' violations for CCPM §5 禁区."""
    violations: list[str] = []
    for path in sorted(TIME_PACKAGE_DIR.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            # Ban-list data rows are string literals naming forbidden kinds/objectives.
            if stripped.startswith('"') or stripped.startswith("'"):
                continue
            if "FORBIDDEN" in stripped:
                continue
            for snippet in FORBIDDEN_SOURCE_SNIPPETS:
                if snippet in line:
                    violations.append(f"{path.name}:{i}: {stripped}")
    return violations


def assert_ortools_role_pins() -> None:
    assert ORTOOLS_ROLE == "window_loading_and_conflict_detection_only"
    assert OBJECTIVE_POLICY == (
        "minimize_drum_completion_then_red_buffer_exposure"
    )
    assert FORBIDDEN_OBJECTIVE == "maximize_completion"
    assert "MiscPractice" in FORBIDDEN_FILLER_KINDS
