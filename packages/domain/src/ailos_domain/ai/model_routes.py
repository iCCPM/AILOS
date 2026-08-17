"""Model profiles + routes — role × capability → profile_ref (TP-28/31/32).

Infrastructure only: no domain events, no Evidence. API keys live in a separate
key store; profiles hold ``api_key_ref`` only. Routes select a profile; the
router resolves endpoint/model/key via the profile. Masked previews never
include the full secret. Audit hashes must never hash the raw key.

TP-32: reusable ModelProfile; UpdateModelRoute binds profile_ref; connection
test acts on profiles. CI keeps ``force_stub=True``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from ailos_domain.ai.errors import ProviderError
from ailos_domain.ai.openai_compatible import (
    OpenAICompatibleClient,
    is_stub_provider,
    normalize_provider,
    sanitize_secret,
    uses_openai_compatible_wire,
)
from ailos_domain.ai.ports import CapabilityAwareStubRouter
from ailos_domain.ai.registry import AICapability, AIRole

DEFAULT_PROVIDER = "stub"
DEFAULT_MODEL_ID = "stub-model:v1"
DEFAULT_STUB_PROFILE_ID = "profile-stub-default"
DEFAULT_STUB_PROFILE_NAME = "本地 Stub"


def mask_api_key(raw: str | None) -> str | None:
    """Show first/last 4 chars only; short secrets become fully masked."""
    if raw is None:
        return None
    text = str(raw)
    if not text:
        return None
    if len(text) <= 8:
        return "*" * len(text)
    return f"{text[:4]}…{text[-4:]}"


@dataclass(frozen=True, slots=True)
class ModelProfileEntry:
    profile_id: str
    display_name: str
    provider: str = DEFAULT_PROVIDER
    model_id: str = DEFAULT_MODEL_ID
    endpoint: str | None = None
    api_key_ref: str | None = None

    def to_public_dict(self, *, api_key_masked: str | None = None) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "display_name": self.display_name,
            "provider": self.provider,
            "model_id": self.model_id,
            "endpoint": self.endpoint,
            "api_key_ref": self.api_key_ref,
            "api_key_masked": api_key_masked,
        }


@dataclass(frozen=True, slots=True)
class ModelRouteEntry:
    role: str
    capability: str | None
    profile_ref: str | None = None

    def route_key(self) -> str:
        cap = self.capability if self.capability else ""
        return f"{self.role}|{cap}"

    def to_public_dict(
        self,
        *,
        profile: ModelProfileEntry | None = None,
        api_key_masked: str | None = None,
    ) -> dict[str, Any]:
        p = profile
        return {
            "role": self.role,
            "capability": self.capability,
            "profile_ref": self.profile_ref,
            "provider": p.provider if p else DEFAULT_PROVIDER,
            "model_id": p.model_id if p else DEFAULT_MODEL_ID,
            "endpoint": p.endpoint if p else None,
            "api_key_ref": p.api_key_ref if p else None,
            "api_key_masked": api_key_masked,
        }


@dataclass
class ApiKeyStore:
    """Local API key vault — never log or put raw values into events/audit."""

    _secrets: dict[str, str] = field(default_factory=dict)

    def put(self, raw: str, *, key_ref: str | None = None) -> str:
        ref = key_ref or f"key-{uuid4().hex[:12]}"
        self._secrets[ref] = raw
        return ref

    def get(self, key_ref: str | None) -> str | None:
        if not key_ref:
            return None
        return self._secrets.get(key_ref)

    def masked(self, key_ref: str | None) -> str | None:
        return mask_api_key(self.get(key_ref))

    def clear(self) -> None:
        self._secrets.clear()


def default_stub_profile() -> ModelProfileEntry:
    return ModelProfileEntry(
        profile_id=DEFAULT_STUB_PROFILE_ID,
        display_name=DEFAULT_STUB_PROFILE_NAME,
        provider=DEFAULT_PROVIDER,
        model_id=DEFAULT_MODEL_ID,
    )


def default_model_profiles() -> list[ModelProfileEntry]:
    return [default_stub_profile()]


def default_model_routes() -> list[ModelRouteEntry]:
    """Seed one stub-profile route per role (+ capability variants used in CI)."""
    routes: list[ModelRouteEntry] = []
    for role in AIRole:
        routes.append(
            ModelRouteEntry(
                role=role.value,
                capability=None,
                profile_ref=DEFAULT_STUB_PROFILE_ID,
            )
        )
    for role, cap in (
        (AIRole.TEACHER, AICapability.OCR_ANALYSIS),
        (AIRole.EXAMINER, AICapability.GENERATING),
        (AIRole.EXAMINER, AICapability.REVIEWING),
        (AIRole.TEACHER, AICapability.DIAGNOSING),
    ):
        routes.append(
            ModelRouteEntry(
                role=role.value,
                capability=cap.value,
                profile_ref=DEFAULT_STUB_PROFILE_ID,
            )
        )
    # TP-38: visible Collecting row; unbound until AI 路由页 selects a profile.
    routes.append(
        ModelRouteEntry(
            role=AIRole.TEACHER.value,
            capability=AICapability.COLLECTING.value,
            profile_ref=None,
        )
    )
    return routes


class ProfileInUseError(ValueError):
    """Raised when deleting a profile that routes still reference."""


@dataclass
class ModelRouteStore:
    """In-process profiles + routes; routes bind ``profile_ref`` (TP-32)."""

    routes: dict[str, ModelRouteEntry] = field(default_factory=dict)
    profiles: dict[str, ModelProfileEntry] = field(default_factory=dict)
    keys: ApiKeyStore = field(default_factory=ApiKeyStore)

    def __post_init__(self) -> None:
        if not self.profiles:
            for profile in default_model_profiles():
                self.profiles[profile.profile_id] = profile
        if not self.routes:
            for entry in default_model_routes():
                self.routes[entry.route_key()] = entry

    def get_profile(self, profile_id: str | None) -> ModelProfileEntry | None:
        if not profile_id:
            return None
        return self.profiles.get(profile_id)

    def resolve_profile(self, role: str, capability: str | None) -> ModelProfileEntry:
        route = self.resolve(role, capability)
        profile = self.get_profile(route.profile_ref)
        if profile is not None:
            return profile
        return default_stub_profile()

    def resolve(self, role: str, capability: str | None) -> ModelRouteEntry:
        key = f"{role}|{capability or ''}"
        if key in self.routes:
            return self.routes[key]
        dialogue = f"{role}|"
        if dialogue in self.routes:
            return self.routes[dialogue]
        return ModelRouteEntry(
            role=role,
            capability=capability,
            profile_ref=DEFAULT_STUB_PROFILE_ID,
        )

    def upsert_profile(
        self,
        *,
        display_name: str,
        provider: str,
        model_id: str,
        profile_id: str | None = None,
        endpoint: str | None = None,
        api_key: str | None = None,
        api_key_ref: str | None = None,
    ) -> ModelProfileEntry:
        """Create/update a profile; reuse existing ``api_key_ref`` when rewriting key."""
        pid = (profile_id or "").strip() or f"profile-{uuid4().hex[:12]}"
        existing = self.profiles.get(pid)
        ref = api_key_ref
        if ref is None and existing is not None:
            ref = existing.api_key_ref
        if api_key is not None and str(api_key).strip():
            # Reuse prior ref to avoid orphan key rows on repeated saves.
            ref = self.keys.put(str(api_key), key_ref=ref)
        elif existing is not None and ref is None:
            ref = existing.api_key_ref
        entry = ModelProfileEntry(
            profile_id=pid,
            display_name=display_name,
            provider=normalize_provider(provider) or DEFAULT_PROVIDER,
            model_id=model_id,
            endpoint=endpoint,
            api_key_ref=ref,
        )
        self.profiles[pid] = entry
        return entry

    def delete_profile(self, profile_id: str) -> None:
        refs = [
            e.route_key()
            for e in self.routes.values()
            if e.profile_ref == profile_id
        ]
        if refs:
            raise ProfileInUseError(
                f"profile {profile_id!r} is referenced by routes: {', '.join(refs)}"
            )
        self.profiles.pop(profile_id, None)

    def upsert_route(
        self,
        *,
        role: str,
        capability: str | None,
        profile_ref: str,
    ) -> ModelRouteEntry:
        if profile_ref not in self.profiles:
            raise KeyError(f"unknown profile_ref {profile_ref!r}")
        entry = ModelRouteEntry(
            role=role,
            capability=capability,
            profile_ref=profile_ref,
        )
        self.routes[entry.route_key()] = entry
        return entry

    def upsert(
        self,
        *,
        role: str,
        capability: str | None,
        provider: str,
        model_id: str,
        endpoint: str | None = None,
        api_key: str | None = None,
        api_key_ref: str | None = None,
        profile_ref: str | None = None,
        display_name: str | None = None,
    ) -> ModelRouteEntry:
        """Test/compat helper: ensure a profile then bind the route to it.

        Prefer ``upsert_profile`` + ``upsert_route`` in new code. When
        ``profile_ref`` is set, only the route binding is updated.
        """
        if profile_ref is not None and str(profile_ref).strip():
            return self.upsert_route(
                role=role, capability=capability, profile_ref=str(profile_ref)
            )
        existing_route = self.routes.get(f"{role}|{capability or ''}")
        reuse_profile_id = (
            existing_route.profile_ref
            if existing_route and existing_route.profile_ref
            else None
        )
        # Do not overwrite the shared default stub profile in place.
        if reuse_profile_id == DEFAULT_STUB_PROFILE_ID:
            reuse_profile_id = None
        name = display_name or (
            role if not capability else f"{role} · {capability}"
        )
        profile = self.upsert_profile(
            profile_id=reuse_profile_id,
            display_name=name,
            provider=provider,
            model_id=model_id,
            endpoint=endpoint,
            api_key=api_key,
            api_key_ref=api_key_ref,
        )
        return self.upsert_route(
            role=role, capability=capability, profile_ref=profile.profile_id
        )

    def list_profiles_public(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for profile in sorted(self.profiles.values(), key=lambda p: p.display_name):
            out.append(
                profile.to_public_dict(
                    api_key_masked=self.keys.masked(profile.api_key_ref)
                )
            )
        return out

    def list_public(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for entry in sorted(self.routes.values(), key=lambda e: e.route_key()):
            profile = self.get_profile(entry.profile_ref)
            masked = (
                self.keys.masked(profile.api_key_ref) if profile is not None else None
            )
            out.append(entry.to_public_dict(profile=profile, api_key_masked=masked))
        return out

    def reset(self) -> None:
        self.keys.clear()
        self.routes.clear()
        self.profiles.clear()
        for profile in default_model_profiles():
            self.profiles[profile.profile_id] = profile
        for entry in default_model_routes():
            self.routes[entry.route_key()] = entry


@dataclass
class ConfigurableModelRouter:
    """ModelRouter that reads ModelRouteStore profiles on every ``complete``.

    Default / CI (``force_stub=True``): never opens a network socket.
    Live: non-stub ``provider`` (deepseek / kimi / opencode / …) +
    ``force_stub=False`` → OpenAI-compatible chat completions dial.
    Failures raise ``ProviderError`` — never silently fall back to stub.
    """

    store: ModelRouteStore
    stub: CapabilityAwareStubRouter = field(
        default_factory=lambda: CapabilityAwareStubRouter(model_id=DEFAULT_MODEL_ID)
    )
    force_stub: bool = True
    live: OpenAICompatibleClient = field(default_factory=OpenAICompatibleClient)
    _last_model_id: str = DEFAULT_MODEL_ID

    @property
    def model_id(self) -> str:
        return self._last_model_id

    def complete(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> Mapping[str, Any] | str:
        profile = self.store.resolve_profile(role, capability)
        self._last_model_id = profile.model_id
        if self.force_stub or is_stub_provider(profile.provider):
            self.stub.model_id = profile.model_id
            return self.stub.complete(role=role, capability=capability, prompt=prompt)

        if not uses_openai_compatible_wire(profile.provider):
            raise ProviderError(
                f"unsupported provider {profile.provider!r}",
                category="config",
                provider=profile.provider,
            )

        secret = self.store.keys.get(profile.api_key_ref)
        if not profile.endpoint or not str(profile.endpoint).strip():
            raise ProviderError(
                f"{profile.provider} profile requires endpoint",
                category="config",
                provider=profile.provider,
            )
        if not secret:
            raise ProviderError(
                f"{profile.provider} profile requires api key",
                category="config",
                provider=profile.provider,
            )
        try:
            return self.live.complete(
                endpoint=str(profile.endpoint),
                model_id=profile.model_id,
                api_key=secret,
                prompt=prompt,
                role=role,
                capability=capability,
            )
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 — surface as provider failure
            raise ProviderError(
                sanitize_secret(f"provider call failed: {exc}", secret),
                category="network",
                provider=profile.provider,
            ) from exc

    def test_connection(
        self, *, role: str, capability: str | None
    ) -> dict[str, Any]:
        """Settings connection test via the route's bound profile."""
        profile = self.store.resolve_profile(role, capability)
        return self.test_profile_connection(profile_id=profile.profile_id)

    def test_profile_connection(self, *, profile_id: str) -> dict[str, Any]:
        """TP-32 — connection test acts on a model profile."""
        profile = self.store.get_profile(profile_id)
        if profile is None:
            return {
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": f"unknown profile {profile_id!r}",
                "profile_id": profile_id,
            }
        masked = self.store.keys.masked(profile.api_key_ref)
        base = {
            "profile_id": profile.profile_id,
            "display_name": profile.display_name,
            "provider": profile.provider,
            "model_id": profile.model_id,
            "endpoint": profile.endpoint,
            "api_key_masked": masked,
        }
        if self.force_stub or is_stub_provider(profile.provider):
            return {
                **base,
                "ok": True,
                "mode": "stub",
                "detail": "connection_test_stub_ok",
            }

        if not uses_openai_compatible_wire(profile.provider):
            return {
                **base,
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": f"unsupported provider {profile.provider!r}",
            }

        secret = self.store.keys.get(profile.api_key_ref)
        if not profile.endpoint or not str(profile.endpoint).strip():
            return {
                **base,
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": f"{profile.provider} profile requires endpoint",
            }
        if not secret:
            return {
                **base,
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": f"{profile.provider} profile requires api key",
            }
        try:
            probe = self.live.probe(
                endpoint=str(profile.endpoint),
                model_id=profile.model_id,
                api_key=secret,
            )
            return {
                **base,
                "ok": True,
                "mode": "live",
                "http_status": probe.get("http_status"),
                "latency_ms": probe.get("latency_ms"),
                "detail": probe.get("detail", "connection_test_live_ok"),
            }
        except ProviderError as exc:
            return {
                **base,
                "ok": False,
                "mode": "live",
                "http_status": exc.http_status,
                "error_category": exc.category,
                "detail": sanitize_secret(exc.detail, secret),
            }


def assert_no_secret_in_text(text: str, secrets: Mapping[str, str]) -> None:
    """Test helper: fail if any stored API key appears in ``text``."""
    for ref, secret in secrets.items():
        if secret and secret in text:
            raise AssertionError(f"api key for {ref} leaked into text")
