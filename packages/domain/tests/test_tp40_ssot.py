"""TP-40: P1 SSOT 口径与现行文档链接检查."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS = REPO_ROOT / "docs"

SKIP_DIR_NAMES = {
    ".git",
    "node_modules",
    ".venv",
    "dist",
    "build",
    "__pycache__",
    "logs",
    ".cursor",
}

# Quoted in TP-40 AC; the quote itself is not a remnant.
_AC_QUOTE_DOMAIN_BAN = "Phase 1 领域禁止非数学 Goal"
CANONICAL_NEXT_ACTION = "考试→作业→Forgetting/红缓冲→Drum→链"
MD_LINK = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
NEXT_ACTION_RANK_HINT = re.compile(
    r"(优先级函数|Next Action 文档优先级|学校优先级)"
)


def _iter_text_files() -> list[Path]:
    out: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() not in {".md", ".py", ".ts", ".tsx"}:
            continue
        out.append(path)
    return out


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _strip_tp40_ac_quotes(text: str, rel: str) -> str:
    if rel.replace("\\", "/") != "docs/AILOS_TASK_PACKAGES.md":
        return text
    return text.replace(f"“{_AC_QUOTE_DOMAIN_BAN}”", "").replace(
        f'"{_AC_QUOTE_DOMAIN_BAN}"', ""
    )


def test_no_phase1_domain_ban_on_non_math_goals() -> None:
    hits: list[str] = []
    needles = (
        "Phase 1 领域禁止非数学 Goal",
        "Phase 1 禁止非数学 Goal",
        "领域禁止非数学 Goal",
    )
    for path in _iter_text_files():
        if path.name == "test_tp40_ssot.py":
            continue
        rel = str(path.relative_to(REPO_ROOT))
        text = _strip_tp40_ac_quotes(_read(path), rel)
        for needle in needles:
            if needle in text:
                hits.append(f"{rel}: {needle}")
    assert hits == [], "domain-ban remnants:\n" + "\n".join(hits)


def test_next_action_docs_use_school_context_priority() -> None:
    stale = (
        "Drum > 红缓冲 > 到期遗忘 > 链上下一项",
        "Drum > 红缓冲 > 到期遗忘",
    )
    hits: list[str] = []
    for path in DOCS.glob("*.md"):
        text = _read(path)
        name = path.name
        if "SUPERSEDED" in text and name in {
            "AILOS_LEARNING_LOOP.md",
            "AILOS_STUDENT_DIGITAL_TWIN.md",
        }:
            continue
        for phrase in stale:
            if phrase in text:
                hits.append(f"{name}: stale rank {phrase!r}")
        if name == "AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md":
            assert CANONICAL_NEXT_ACTION in text, name
        if name == "AILOS_SCHOOL_CONTEXT.md":
            assert "1. 校内考试" in text
            assert "2. 到期/将到期学校作业" in text
        if name == "AILOS_DETERMINISTIC_AI_BOUNDARY.md" and NEXT_ACTION_RANK_HINT.search(
            text
        ):
            assert CANONICAL_NEXT_ACTION in text, name
    assert hits == [], "Next Action rank remnants:\n" + "\n".join(hits)


def test_tp30_tp34_traceability_have_no_robots_pre_gate() -> None:
    packages = _read(DOCS / "AILOS_TASK_PACKAGES.md")
    trace = _read(DOCS / "TRACEABILITY.md")

    def _tp_section(src: str, heading: str) -> str:
        start = src.index(heading)
        nxt = re.search(r"\n### (?:TP-|\w)", src[start + len(heading) :])
        end = start + len(heading) + (nxt.start() if nxt else len(src))
        return src[start:end]

    tp30 = _tp_section(packages, "### TP-30 ")
    tp34 = _tp_section(packages, "### TP-34 ")
    assert "无 robots" in tp30 or "无 robots/ToS" in tp30
    assert "与 robots 检查" not in tp30
    assert "robots.txt 检查对智能采集路径同样生效" not in tp34
    assert "无 robots" in tp34
    assert "仍守 crawl_policy/robots" not in trace
    for line in trace.splitlines():
        if "| TP-30 |" in line:
            assert "robots" not in line.replace("无 robots", "")
            assert "无 robots" in line or "仅守 crawl_policy" in line


def test_index_and_traceability_are_not_mock_only_or_future_impl() -> None:
    index = _read(DOCS / "INDEX.md")
    trace = _read(DOCS / "TRACEABILITY.md")
    readme = _read(REPO_ROOT / "README.md")
    assert "五页 mock" not in index
    assert "仅五页 mock" not in index
    assert "Implementation (future)" not in trace
    assert "Implementation (Phase 1)" in trace
    assert "非仅五页 mock" in readme
    assert "P1_TRIAL_BASELINE.md" in index


def test_docs_relative_markdown_links_resolve() -> None:
    missing: list[str] = []
    scan_roots = [DOCS, REPO_ROOT / "prompts", REPO_ROOT / "AGENTS.md", REPO_ROOT / "README.md"]
    files: list[Path] = []
    for root in scan_roots:
        if root.is_file():
            files.append(root)
        else:
            files.extend(root.rglob("*.md"))
    for path in files:
        text = _read(path)
        for match in MD_LINK.finditer(text):
            target = match.group(2).strip()
            if target.startswith(("http://", "https://", "mailto:", "#", "/")):
                continue
            href = target.split("#", 1)[0].strip()
            if not href:
                continue
            dest = (path.parent / href).resolve()
            if not dest.exists():
                missing.append(f"{path.relative_to(REPO_ROOT)} -> {target}")
    assert missing == [], "broken markdown links:\n" + "\n".join(missing)
