"""Browser-use intelligent extraction adapter (TP-34).

Live path lazily imports ``browser-use`` + Playwright (optional deps).
CI / tests inject ``MockBrowserRunner`` — never imports Playwright.

Owner one-time setup (not CI)::

    uv sync --extra smart-crawl
    playwright install chromium
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from ailos_domain.ai.openai_compatible import normalize_openai_base

_FLASH_HINTS = ("flash", "mini", "lite", "nano", "small", "haiku", "fast")
_ABANDON_MARKERS = (
    ("captcha", "captcha"),
    ("验证码", "captcha"),
    ("login", "login_wall"),
    ("登录", "login_wall"),
    ("paywall", "paywall"),
    ("付费", "paywall"),
    ("会员", "paywall"),
)


@dataclass(frozen=True, slots=True)
class ExtractedQuestion:
    """Structured question proposal — LLM output before Ingestion."""

    stem: str
    options: tuple[str, ...] = ()
    answer: str | None = None
    explanation: str | None = None
    knowledge_point_candidates: tuple[str, ...] = ()
    source_url: str | None = None

    def to_paste_text(self) -> str:
        """Serialize to the same free-text shape as IngestContentPaste."""
        lines = [f"题干：{self.stem.strip()}"]
        if self.options:
            lines.append("选项：")
            for i, opt in enumerate(self.options):
                label = chr(ord("A") + i) if i < 26 else str(i + 1)
                lines.append(f"{label}. {opt}")
        if self.answer:
            lines.append(f"答案：{self.answer}")
        if self.explanation:
            lines.append(f"解析：{self.explanation}")
        if self.knowledge_point_candidates:
            lines.append(
                "知识点候选：" + "、".join(self.knowledge_point_candidates)
            )
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stem": self.stem,
            "options": list(self.options),
            "answer": self.answer,
            "explanation": self.explanation,
            "knowledge_point_candidates": list(self.knowledge_point_candidates),
            "source_url": self.source_url,
        }


@dataclass
class AgentRunResult:
    """Adapter outcome — console summary fields; not a domain event."""

    status: str  # ok | abandoned | error
    questions: list[ExtractedQuestion] = field(default_factory=list)
    pages_visited: int = 0
    max_pages: int = 0
    token_usage: dict[str, int] = field(
        default_factory=lambda: {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
    )
    abandon_reason: str | None = None
    detail: str | None = None
    raw_final: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "questions": [q.to_dict() for q in self.questions],
            "extracted_count": len(self.questions),
            "pages_visited": self.pages_visited,
            "max_pages": self.max_pages,
            "token_usage": dict(self.token_usage),
            "abandon_reason": self.abandon_reason,
            "detail": self.detail,
        }


class BrowserRunner(Protocol):
    """Pluggable runner — live browser-use or CI mock."""

    def run(
        self,
        *,
        task: str,
        base_url: str,
        max_pages: int,
        llm_config: Mapping[str, Any],
    ) -> AgentRunResult: ...


def build_extract_task(*, base_url: str, max_items: int) -> str:
    return (
        f"从站点 {base_url} 开始，定位中考数学题列表页，"
        f"抽取最多 {max_items} 道题。"
        "每题输出题干、选项（若有）、答案、解析、知识点标签候选。"
        "最终只返回 JSON 对象："
        '{"questions":[{"stem":"...","options":[],"answer":"...","explanation":"...",'
        '"knowledge_point_candidates":[],"source_url":"..."}],'
        '"pages_visited":N,"abandon_reason":null}。'
        "若遇验证码、登录墙或付费墙，停止并在 abandon_reason 填 captcha|login_wall|paywall；"
        "禁止绕过付费墙或破解验证码。"
    )


def parse_agent_json_payload(raw: str) -> tuple[list[ExtractedQuestion], str | None, int]:
    """Parse model/final-answer JSON into questions + optional abandon + pages."""
    text = raw.strip()
    if not text:
        return [], None, 0
    # Prefer fenced JSON.
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fence.group(1) if fence else text
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start < 0 or end <= start:
        return [], None, 0
    try:
        loaded = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return [], None, 0
    if not isinstance(loaded, dict):
        return [], None, 0
    abandon = loaded.get("abandon_reason")
    abandon_s = str(abandon).strip() if abandon else None
    pages = int(loaded.get("pages_visited") or 0)
    questions: list[ExtractedQuestion] = []
    raw_qs = loaded.get("questions") or []
    if isinstance(raw_qs, list):
        for row in raw_qs:
            if not isinstance(row, Mapping):
                continue
            stem = str(row.get("stem") or "").strip()
            if not stem:
                continue
            opts = row.get("options") or []
            options = tuple(str(o) for o in opts) if isinstance(opts, list) else ()
            kps = row.get("knowledge_point_candidates") or []
            kp_t = tuple(str(k) for k in kps) if isinstance(kps, list) else ()
            questions.append(
                ExtractedQuestion(
                    stem=stem,
                    options=options,
                    answer=(
                        str(row["answer"]).strip()
                        if row.get("answer") is not None
                        else None
                    ),
                    explanation=(
                        str(row["explanation"]).strip()
                        if row.get("explanation") is not None
                        else None
                    ),
                    knowledge_point_candidates=kp_t,
                    source_url=(
                        str(row["source_url"]).strip()
                        if row.get("source_url")
                        else None
                    ),
                )
            )
    return questions, abandon_s or None, pages


def detect_abandon_in_text(text: str) -> str | None:
    low = text.lower()
    for marker, code in _ABANDON_MARKERS:
        if marker.lower() in low or marker in text:
            return code
    return None


def chat_openai_kwargs(llm_config: Mapping[str, Any]) -> dict[str, Any]:
    """Kwargs for browser-use 0.13.8 ``ChatOpenAI``.

    Default ``ainvoke`` attaches ``response_format={type: json_schema}``
    (see ``browser_use/llm/openai/chat.py``). OpenCode Go rejects that type
    (owner 2026-08-17: "This response_format type is unavailable now").
    Official flags: ``dont_force_structured_output`` omits ``response_format``;
    ``add_schema_to_system_prompt`` keeps Agent JSON via the system prompt.
    Final question JSON is parsed by ``parse_agent_json_payload`` (text fallback).
    """
    model = str(llm_config.get("model_id") or "gpt-4.1-mini")
    raw_base = str(llm_config.get("endpoint") or "").strip() or None
    # openai SDK appends /chat/completions itself — strip it from pasted full URLs
    # (owner live evidence 2026-08-17: full path caused .../chat/completions/chat/completions 404).
    base = normalize_openai_base(raw_base) if raw_base else None
    key = str(llm_config.get("api_key") or "").strip() or "missing"
    kwargs: dict[str, Any] = {
        "model": model,
        "api_key": key,
        "dont_force_structured_output": True,
        "add_schema_to_system_prompt": True,
    }
    if base:
        kwargs["base_url"] = base
    return kwargs


def chat_openai_ainvoke_body(
    *,
    model: str,
    messages: Sequence[Mapping[str, Any]],
    output_format: Any | None = None,
    dont_force_structured_output: bool = True,
) -> dict[str, Any]:
    """Mirror browser-use 0.13.8 ``ChatOpenAI.ainvoke`` JSON body (no SDK).

    Agent steps always pass a Pydantic ``output_format``. With
    ``dont_force_structured_output=True`` the SDK omits ``response_format``.
    """
    body: dict[str, Any] = {"model": model, "messages": list(messages)}
    if output_format is not None and not dont_force_structured_output:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "agent_output", "strict": True},
        }
    return body


def pick_flash_profile(
    profiles: Sequence[Mapping[str, Any]],
) -> Mapping[str, Any] | None:
    """Prefer flash/mini/lite profiles; skip pure stub when a live one exists."""
    rows = list(profiles)
    if not rows:
        return None

    def score(p: Mapping[str, Any]) -> tuple[int, str]:
        mid = str(p.get("model_id") or "").lower()
        name = str(p.get("display_name") or "").lower()
        provider = str(p.get("provider") or "").lower()
        flash = any(h in mid or h in name for h in _FLASH_HINTS)
        stub = provider in {"stub", ""} or "stub" in mid
        # Higher is better.
        return (2 if flash and not stub else 1 if not stub else 0, mid)

    ranked = sorted(rows, key=score, reverse=True)
    return ranked[0]


def robots_allows(url: str, *, user_agent: str = "AILOS-SmartExtract/1.0") -> bool:
    """stdlib robots.txt check — same gate as httpx fetcher path."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    origin = f"{parsed.scheme}://{parsed.netloc}"
    rp = RobotFileParser()
    robots_url = f"{origin}/robots.txt"
    try:
        import urllib.request

        with urllib.request.urlopen(robots_url, timeout=8) as resp:  # noqa: S310
            rp.parse(resp.read().decode("utf-8", errors="ignore").splitlines())
    except Exception:  # noqa: BLE001 — missing robots → allow (same as fetcher)
        rp.parse([])
    return bool(rp.can_fetch(user_agent, url))


@dataclass
class MockBrowserRunner:
    """Deterministic offline runner — CI zero network / zero Playwright."""

    questions: list[ExtractedQuestion] = field(default_factory=list)
    pages_visited: int = 1
    abandon_reason: str | None = None
    token_usage: dict[str, int] = field(
        default_factory=lambda: {
            "prompt_tokens": 120,
            "completion_tokens": 80,
            "total_tokens": 200,
        }
    )

    def run(
        self,
        *,
        task: str,
        base_url: str,
        max_pages: int,
        llm_config: Mapping[str, Any],
    ) -> AgentRunResult:
        void = task  # silence unused in lint when only checking side effects
        _ = (void, llm_config)
        if self.abandon_reason:
            return AgentRunResult(
                status="abandoned",
                questions=[],
                pages_visited=min(1, max_pages),
                max_pages=max_pages,
                token_usage=dict(self.token_usage),
                abandon_reason=self.abandon_reason,
                detail=f"abandoned:{self.abandon_reason}",
            )
        qs = list(self.questions)
        if not qs:
            qs = [
                ExtractedQuestion(
                    stem="用求根公式解 x² − 2x − 3 = 0，写出两根。",
                    options=(),
                    answer="x=3 或 x=-1",
                    explanation="Δ=16，x=(2±4)/2。",
                    knowledge_point_candidates=("ALG-QUAD-L4-formula",),
                    source_url=f"{base_url.rstrip('/')}/q1",
                )
            ]
        return AgentRunResult(
            status="ok",
            questions=qs[: max(0, max_pages)],
            pages_visited=min(self.pages_visited, max_pages),
            max_pages=max_pages,
            token_usage=dict(self.token_usage),
            detail="mock_ok",
        )


@dataclass
class LiveBrowserUseRunner:
    """Runtime runner — lazy-imports browser-use (optional extra ``smart-crawl``)."""

    def run(
        self,
        *,
        task: str,
        base_url: str,
        max_pages: int,
        llm_config: Mapping[str, Any],
    ) -> AgentRunResult:
        try:
            import asyncio

            from browser_use import Agent, ChatOpenAI  # type: ignore[import-not-found]
        except ImportError:
            return AgentRunResult(
                status="error",
                max_pages=max_pages,
                detail=(
                    "browser-use/playwright not installed; "
                    "uv sync --extra smart-crawl && playwright install chromium"
                ),
                abandon_reason=None,
            )

        try:
            llm = ChatOpenAI(**chat_openai_kwargs(llm_config))

            async def _go() -> Any:
                agent = Agent(task=task, llm=llm)
                return await agent.run(max_steps=max(1, max_pages))

            history = asyncio.run(_go())
        except Exception as exc:  # noqa: BLE001
            abandon = detect_abandon_in_text(str(exc))
            if abandon:
                return AgentRunResult(
                    status="abandoned",
                    max_pages=max_pages,
                    abandon_reason=abandon,
                    detail=str(exc),
                )
            return AgentRunResult(
                status="error",
                max_pages=max_pages,
                detail=f"browser_use_failed: {exc}",
            )

        final_text = ""
        tokens = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        # browser-use history APIs vary by version — tolerate duck typing.
        try:
            if hasattr(history, "final_result"):
                fr = history.final_result()
                final_text = fr if isinstance(fr, str) else str(fr or "")
            elif hasattr(history, "extracted_content"):
                parts = history.extracted_content()
                final_text = "\n".join(str(p) for p in (parts or []))
            else:
                final_text = str(history)
        except Exception:  # noqa: BLE001
            final_text = str(history)

        questions, abandon, pages = parse_agent_json_payload(final_text)
        if not abandon:
            abandon = detect_abandon_in_text(final_text)
        if abandon and not questions:
            return AgentRunResult(
                status="abandoned",
                questions=[],
                pages_visited=pages or 1,
                max_pages=max_pages,
                token_usage=tokens,
                abandon_reason=abandon,
                detail=f"abandoned:{abandon}",
                raw_final=final_text[:2000],
            )
        return AgentRunResult(
            status="ok" if questions else "error",
            questions=questions,
            pages_visited=pages or min(1, max_pages),
            max_pages=max_pages,
            token_usage=tokens,
            detail="live_ok" if questions else "no_questions_parsed",
            raw_final=final_text[:2000],
        )


@dataclass
class BrowserUseExtractionAgent:
    """TP-34 adapter — ModelProfile-driven LLM + pluggable browser runner."""

    runner: BrowserRunner
    user_agent: str = "AILOS-SmartExtract/1.0"

    def extract(
        self,
        *,
        base_url: str,
        max_pages: int,
        llm_config: Mapping[str, Any],
        check_robots: bool = True,
    ) -> AgentRunResult:
        url = base_url.strip()
        if not url:
            return AgentRunResult(status="error", detail="base_url required")
        cap = max(0, int(max_pages))
        if cap <= 0:
            return AgentRunResult(
                status="error",
                detail="max_pages must be > 0 (crawl_policy.max_urls_per_run)",
                max_pages=cap,
            )
        if check_robots and not robots_allows(url, user_agent=self.user_agent):
            return AgentRunResult(
                status="abandoned",
                abandon_reason="robots_disallowed",
                detail=f"robots.txt disallows {url}",
                max_pages=cap,
            )
        task = build_extract_task(base_url=url, max_items=cap)
        result = self.runner.run(
            task=task,
            base_url=url,
            max_pages=cap,
            llm_config=llm_config,
        )
        # Hard cap questions to max_pages (pages ≈ items budget).
        if len(result.questions) > cap:
            result.questions = result.questions[:cap]
        result.max_pages = cap
        return result


def default_mock_agent(
    *,
    questions: list[ExtractedQuestion] | None = None,
    abandon_reason: str | None = None,
) -> BrowserUseExtractionAgent:
    return BrowserUseExtractionAgent(
        runner=MockBrowserRunner(
            questions=list(questions or []),
            abandon_reason=abandon_reason,
        )
    )
