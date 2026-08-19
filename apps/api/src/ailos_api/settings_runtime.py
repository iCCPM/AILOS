"""Settings runtime — AppSettingsQuery + config mutation (TP-28/32).

Config is infrastructure: no domain events, no Evidence.
"""

from __future__ import annotations

import os
from datetime import time
from typing import Any
from uuid import UUID

from ailos_domain.ai import (
    CapabilityAwareStubRouter,
    ConfigurableModelRouter,
    ModelRouteStore,
    ProfileInUseError,
)
from ailos_domain.ai.registry import AICapability
from ailos_domain.content import CrawlPolicy, IdleWindow
from ailos_domain.fixtures import ACCOUNT_A_ID, STUDENT_A_ID, student_a_profile
from ailos_domain.planning.planning_policy import (
    PlanningPolicy,
    get_planning_policy,
    reset_planning_policy,
    set_planning_policy,
)
from ailos_domain.student import Student, StudentProfile
from ailos_domain.subjects import (
    Stage,
    Subject,
    TargetExam,
    published_content_packs,
    validate_student_profile_enums,
)
from ailos_domain.time.profile import TimeProfile, WeeklyRule

from ailos_api.content_runtime import (
    apply_crawl_policy,
    fetcher_mode,
    get_content_engine,
    reset_content_engine,
)
from ailos_api.settings_persist import (
    delete_model_profile,
    load_model_routes_into,
    persist_crawl_policy,
    persist_idle_windows,
    persist_model_profile,
    persist_model_route,
    persist_planning_policy,
    persist_student_profile,
)

_KP_FORMULA = "ALG-QUAD-L4-formula"
_DEFAULT_TIME_POLICY = "settings-weekly-budget"

# Chinese display for StudentProfileOptionsQuery (web also maps via labels.ts).
_SUBJECT_LABEL_ZH = {
    Subject.MATHEMATICS.value: "数学",
    Subject.CHINESE.value: "语文",
    Subject.ENGLISH.value: "英语",
    Subject.PHYSICS.value: "物理",
    Subject.CHEMISTRY.value: "化学",
}
_EXAM_LABEL_ZH = {
    TargetExam.SHENZHEN_ZHONGKAO.value: "深圳中考",
    TargetExam.GUANGDONG_GAOKAO.value: "广东高考",
}
_STAGE_LABEL_ZH = {
    Stage.JUNIOR_7_9.value: "初中七至九年级",
    Stage.SENIOR_10_12.value: "高中十至十二年级",
}
_PACK_LABEL_ZH = {
    "sz_junior_math": "深圳初中数学",
}


def resolve_ai_force_stub() -> bool:
    """CI / pytest only — never force-stub merely because default provider is stub.

    Runtime: non-stub ``provider`` (deepseek / kimi / opencode / …) dials the
    real endpoint via OpenAI-compatible chat completions.
    Explicit ``AILOS_AI_FORCE_STUB=1`` keeps a global offline switch for ops.
    """
    flag = os.environ.get("AILOS_AI_FORCE_STUB", "").strip().lower()
    if flag in {"1", "true", "yes"}:
        return True
    if os.environ.get("CI"):
        return True
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    return False


class SettingsRuntime:
    """Process-local settings + configurable AI router."""

    def __init__(self) -> None:
        self.route_store = ModelRouteStore()
        load_model_routes_into(self.route_store)
        stub = CapabilityAwareStubRouter(
            responses={
                "dialogue": {
                    "message": (
                        "我在呢。今天要是有点累，我们也可以先只看"
                        "「判别式」里最容易混的那一点。"
                    ),
                    "knowledge_point_ids": [_KP_FORMULA],
                },
                AICapability.OCR_ANALYSIS.value: {
                    "text": "图上是求根公式的讲解草稿",
                    "confidence": 0.92,
                    "knowledge_point_ids": [_KP_FORMULA],
                },
                AICapability.GENERATING.value: {
                    "draft_type": "variant_question",
                    "content_body": "解方程 x² − 4 = 0，写出两根。",
                    "knowledge_point_ids": ["ALG-QUAD-L4-disc"],
                },
            }
        )
        force_stub = resolve_ai_force_stub()
        self.router = ConfigurableModelRouter(
            store=self.route_store,
            stub=stub,
            force_stub=force_stub,
        )
        self._profiles: dict[UUID, StudentProfile] = {}
        self._budgets: dict[UUID, int] = {}
        self._fetcher_override: str | None = None
        # P1 default Student A so AppSettingsQuery works before/without DB rows.
        # Hydrate overlays persisted student_profile when present.
        self._profiles.setdefault(STUDENT_A_ID, student_a_profile())

    def inject_profile(self, student_id: UUID, profile: StudentProfile) -> None:
        """Test/ops injection — production hydrates from student_profile rows."""
        self._profiles[student_id] = profile

    def resolve_student(self, student_id: UUID | None = None) -> Student:
        sid = student_id or STUDENT_A_ID
        profile = self._profiles.get(sid)
        if profile is None:
            raise ValueError(
                f"student_profile not hydrated for {sid}; "
                "persist student_profile or inject_profile in tests"
            )
        student = Student(
            student_id=sid,
            account_id=ACCOUNT_A_ID if sid == STUDENT_A_ID else sid,
            profile=profile,
        )
        budget = self._budgets.get(sid)
        if budget is not None:
            student.attach_time_profile(_budget_time_profile(sid, budget))
        return student

    def app_settings_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        sid = student_id or STUDENT_A_ID
        student = self.resolve_student(sid)
        engine = get_content_engine()
        budget_min = self._budgets.get(sid)
        time_policy_id = None
        if student.time_profiles:
            time_policy_id = student.time_profiles[0].time_policy_id
            if budget_min is None:
                budget_min = sum(r.duration_minutes for r in student.time_profiles[0].weekly_rules)
        fetcher = self._fetcher_override or fetcher_mode()
        return {
            "model_profiles": self.route_store.list_profiles_public(),
            "model_routes": self.route_store.list_public(),
            "crawl_policy": engine.policy.to_dict(),
            "idle_windows": [w.to_dict() for w in engine.idle_windows],
            "fetcher_mode": fetcher,
            "student_profile": student.to_profile_dict(),
            "time_budget": {
                "weekly_budget_minutes": budget_min,
                "time_policy_id": time_policy_id,
            },
            "planning_policy": get_planning_policy().to_dict(),
        }

    def upsert_model_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw_key = payload.get("api_key")
        secret = str(raw_key) if raw_key is not None and str(raw_key).strip() else None
        pid = payload.get("profile_id")
        entry = self.route_store.upsert_profile(
            profile_id=str(pid) if pid is not None and str(pid).strip() else None,
            display_name=str(payload["display_name"]),
            provider=str(payload["provider"]),
            model_id=str(payload["model_id"]),
            endpoint=(
                str(payload["endpoint"])
                if payload.get("endpoint") is not None
                else None
            ),
            api_key=secret,
        )
        persist_model_profile(entry, secret=secret)
        return entry.to_public_dict(
            api_key_masked=self.route_store.keys.masked(entry.api_key_ref)
        )

    def delete_model_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        profile_id = str(payload["profile_id"])
        try:
            self.route_store.delete_profile(profile_id)
        except ProfileInUseError as exc:
            raise ValueError(str(exc)) from exc
        delete_model_profile(profile_id)
        return {"profile_id": profile_id, "deleted": True}

    def update_model_route(self, payload: dict[str, Any]) -> dict[str, Any]:
        capability = payload.get("capability")
        if capability is not None and str(capability).strip() == "":
            capability = None
        elif capability is not None:
            capability = str(capability)

        # TP-32 path: bind profile_ref only (no per-route key writes).
        if "profile_ref" in payload and payload.get("profile_ref") is not None:
            profile_ref = str(payload["profile_ref"])
            try:
                entry = self.route_store.upsert_route(
                    role=str(payload["role"]),
                    capability=capability,
                    profile_ref=profile_ref,
                )
            except KeyError as exc:
                raise ValueError(str(exc)) from exc
            profile = self.route_store.get_profile(profile_ref)
            assert profile is not None
            persist_model_route(entry, profile=profile)
            return entry.to_public_dict(
                profile=profile,
                api_key_masked=self.route_store.keys.masked(profile.api_key_ref),
            )

        if "provider" not in payload or "model_id" not in payload:
            raise ValueError(
                "UpdateModelRoute requires profile_ref (or legacy provider+model_id)"
            )

        # Legacy compat (tests / old clients): provider+model_id → ensure profile.
        raw_key = payload.get("api_key")
        secret = str(raw_key) if raw_key is not None and str(raw_key).strip() else None
        entry = self.route_store.upsert(
            role=str(payload["role"]),
            capability=capability,
            provider=str(payload["provider"]),
            model_id=str(payload["model_id"]),
            endpoint=(
                str(payload["endpoint"])
                if payload.get("endpoint") is not None
                else None
            ),
            api_key=secret,
            api_key_ref=(
                str(payload["api_key_ref"])
                if payload.get("api_key_ref") is not None
                else None
            ),
        )
        profile = self.route_store.get_profile(entry.profile_ref)
        assert profile is not None
        persist_model_profile(profile, secret=secret)
        persist_model_route(entry, profile=profile)
        return entry.to_public_dict(
            profile=profile,
            api_key_masked=self.route_store.keys.masked(profile.api_key_ref),
        )

    def test_model_route(self, payload: dict[str, Any]) -> dict[str, Any]:
        capability = payload.get("capability")
        if capability is not None and str(capability).strip() == "":
            capability = None
        elif capability is not None:
            capability = str(capability)
        return self.router.test_connection(
            role=str(payload["role"]), capability=capability
        )

    def test_model_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.router.test_profile_connection(
            profile_id=str(payload["profile_id"])
        )

    def list_provider_models(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Settings UX — populate model_id dropdown via ``GET /v1/models``."""
        from ailos_domain.ai.errors import ProviderError
        from ailos_domain.ai.openai_compatible import (
            OpenAICompatibleClient,
            is_stub_provider,
            sanitize_secret,
        )

        endpoint = str(payload.get("endpoint") or "").strip()
        if not endpoint:
            return {
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "model_ids": [],
                "detail": "endpoint is required",
            }

        raw_key = payload.get("api_key")
        secret = str(raw_key).strip() if raw_key is not None and str(raw_key).strip() else None
        if secret is None:
            pid = payload.get("profile_id")
            if pid is not None and str(pid).strip():
                profile = self.route_store.get_profile(str(pid))
                if profile is not None:
                    secret = self.route_store.keys.get(profile.api_key_ref)

        provider_hint = str(payload.get("provider") or "").strip()
        if is_stub_provider(provider_hint) and not secret:
            return {
                "ok": True,
                "mode": "stub",
                "model_ids": ["stub-model:v1"],
                "detail": "stub_provider_models",
            }

        if resolve_ai_force_stub():
            return {
                "ok": True,
                "mode": "stub",
                "model_ids": [],
                "detail": "list_models_stub_ci",
            }

        # Key optional: OpenCode Go catalog is public; DeepSeek etc. still need key.
        client = self.router.live
        assert isinstance(client, OpenAICompatibleClient)
        try:
            listed = client.list_models(endpoint=endpoint, api_key=secret)
            return {
                "ok": True,
                "mode": "live",
                "model_ids": listed.get("model_ids", []),
                "http_status": listed.get("http_status"),
                "latency_ms": listed.get("latency_ms"),
                "detail": listed.get("detail", "provider_models_listed"),
            }
        except ProviderError as exc:
            if not secret:
                return {
                    "ok": False,
                    "mode": "live",
                    "error_category": exc.category,
                    "http_status": exc.http_status,
                    "model_ids": [],
                    "detail": (
                        f"{sanitize_secret(exc.detail, secret)}；"
                        "若厂商要求鉴权，请填写 api_key 后再获取"
                    ),
                }
            return {
                "ok": False,
                "mode": "live",
                "error_category": exc.category,
                "http_status": exc.http_status,
                "model_ids": [],
                "detail": sanitize_secret(exc.detail, secret),
            }

    def update_planning_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = get_planning_policy()
        policy = PlanningPolicy(
            exam_priority_hours=float(
                payload.get("exam_priority_hours", current.exam_priority_hours)
            ),
            homework_due_hours=float(
                payload.get("homework_due_hours", current.homework_due_hours)
            ),
        )
        set_planning_policy(policy)
        persist_planning_policy(policy)
        return policy.to_dict()

    def student_profile_options_query(self) -> dict[str, Any]:
        """TP-36 StudentProfileOptionsQuery — locked enum options."""
        return {
            "subjects": [
                {"value": s.value, "label": _SUBJECT_LABEL_ZH[s.value]}
                for s in Subject
            ],
            "target_exams": [
                {"value": e.value, "label": _EXAM_LABEL_ZH[e.value]}
                for e in TargetExam
            ],
            "stages": [
                {"value": s.value, "label": _STAGE_LABEL_ZH[s.value]} for s in Stage
            ],
            "content_packs": [
                {
                    "value": pack,
                    "label": _PACK_LABEL_ZH.get(pack, pack),
                }
                for pack in sorted(published_content_packs())
            ],
        }

    def update_student_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        sid = UUID(str(payload["student_id"]))
        student = self.resolve_student(sid)
        cur = student.profile

        enabled_subjects = payload.get(
            "enabled_subjects", sorted(cur.enabled_subjects)
        )
        target_exam = payload.get("target_exam", cur.target_exam)
        stage = payload.get("stage", cur.stage)
        content_packs_enabled = payload.get(
            "content_packs_enabled", sorted(cur.content_packs_enabled)
        )

        # TP-36: hard enum validation before any in-memory / persist write.
        validate_student_profile_enums(
            enabled_subjects=[str(s) for s in enabled_subjects],
            target_exam=str(target_exam),
            stage=str(stage),
            content_packs_enabled=[str(s) for s in content_packs_enabled],
        )

        profile = StudentProfile(
            enabled_subjects=frozenset(str(s) for s in enabled_subjects),
            target_exam=str(target_exam),
            stage=str(stage),
            content_packs_enabled=frozenset(str(s) for s in content_packs_enabled),
        )
        self._profiles[sid] = profile
        if "weekly_budget_minutes" in payload and payload["weekly_budget_minutes"] is not None:
            self._budgets[sid] = int(payload["weekly_budget_minutes"])
        student = self.resolve_student(sid)
        out = student.to_profile_dict()
        persist_student_profile(out)
        budget = self._budgets.get(sid)
        return {
            "student_profile": out,
            "time_budget": {
                "weekly_budget_minutes": budget,
                "time_policy_id": _DEFAULT_TIME_POLICY if budget is not None else None,
            },
        }

    def update_crawl_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        engine = get_content_engine()
        current = engine.policy
        policy = CrawlPolicy(
            max_concurrent=int(payload.get("max_concurrent", current.max_concurrent)),
            request_interval_seconds=float(
                payload.get(
                    "request_interval_seconds", current.request_interval_seconds
                )
            ),
            max_urls_per_run=int(
                payload.get("max_urls_per_run", current.max_urls_per_run)
            ),
            enabled=bool(payload.get("enabled", current.enabled)),
        )
        applied = apply_crawl_policy(policy)
        persist_crawl_policy(applied.to_dict())

        if "idle_windows" in payload and payload["idle_windows"] is not None:
            windows = tuple(_parse_idle_window(w) for w in payload["idle_windows"])
            engine.set_idle_windows(windows)
            persist_idle_windows([w.to_dict() for w in windows])

        if payload.get("fetcher_mode") in {"stub", "httpx"}:
            self._fetcher_override = str(payload["fetcher_mode"])
            os.environ["AILOS_CONTENT_FETCHER"] = self._fetcher_override
            # Rebuild engine so fetcher binding matches mode.
            reset_content_engine()
            engine = get_content_engine()
            engine.set_crawl_policy(applied)
            if "idle_windows" in payload and payload["idle_windows"] is not None:
                engine.set_idle_windows(
                    tuple(_parse_idle_window(w) for w in payload["idle_windows"])
                )

        return {
            **engine.policy.to_dict(),
            "idle_windows": [w.to_dict() for w in engine.idle_windows],
            "fetcher_mode": self._fetcher_override or fetcher_mode(),
        }


def _parse_idle_window(raw: dict[str, Any]) -> IdleWindow:
    start = _parse_hhmm(str(raw["start"]))
    end = _parse_hhmm(str(raw["end"]))
    label = raw.get("label")
    return IdleWindow(
        start=start,
        end=end,
        label=str(label) if label is not None else None,
    )


def _parse_hhmm(value: str) -> time:
    parts = value.strip().split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return time(hour, minute)


def _budget_time_profile(student_id: UUID, weekly_minutes: int) -> TimeProfile:
    """Spread weekly minutes across Mon–Fri evening slots (declared, not hard-coded hours gate)."""
    per_day = max(1, weekly_minutes // 5)
    rules = tuple(
        WeeklyRule(weekday=d, start_minute=19 * 60, end_minute=19 * 60 + per_day)
        for d in range(5)
    )
    return TimeProfile(
        time_policy_id=_DEFAULT_TIME_POLICY,
        student_id=student_id,
        weekly_rules=rules,
    )


_RUNTIME: SettingsRuntime | None = None


def get_settings_runtime() -> SettingsRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = SettingsRuntime()
    return _RUNTIME


def reset_settings_runtime() -> None:
    global _RUNTIME
    reset_planning_policy()
    _RUNTIME = None
