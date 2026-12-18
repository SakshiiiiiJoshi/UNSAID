"""Mocked integration tests for llm_service safety, privacy, budgets, and API routes."""

import logging
import httpx
import pytest

from app.core.config import Settings
from app.core.logging import SecretRedactingFilter
from app.schemas.chat import ChatRequest, RehearsalSetup
from app.services import llm_service
from app.services.providers.base import (
    BaseLLMProvider,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderResponse,
    ProviderTimeoutError,
    TokenUsage,
)


class StubProvider(BaseLLMProvider):
    def __init__(self, *, name="groq", reply="Synthetic safe companion reply", exc=None, configured=True):
        super().__init__(default_model="stub-model", max_retries=0)
        self.name = name
        self._reply = reply
        self._exc = exc
        self._configured = configured

    @property
    def is_configured(self) -> bool:
        return self._configured

    async def _generate_once(self, **kwargs) -> ProviderResponse:
        if self._exc:
            raise self._exc
        return ProviderResponse(
            text=self._reply,
            provider=self.name,
            model=kwargs["model"],
            inference_location=self.inference_location,
            usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
        )

    async def _stream_once(self, **kwargs):
        if self._exc:
            raise self._exc
        for part in self._reply.split(" "):
            yield part + " "

    async def _classify_once(self, **kwargs):
        raise NotImplementedError


@pytest.mark.anyio
async def test_no_silent_cross_cloud_fallback_and_safe_failure(test_settings: Settings, monkeypatch):
    called_providers: list[str] = []

    def fake_create_provider(name=None, *, settings_obj=None):
        called_providers.append(name or settings_obj.LLM_PROVIDER)
        return StubProvider(name="groq", exc=ProviderTimeoutError("timeout"))

    monkeypatch.setattr(llm_service, "create_provider", fake_create_provider)

    resp = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic stressful day at school", provider="groq"),
        user_id="user-1",
        cfg=test_settings,
    )
    assert called_providers == ["groq"]
    assert resp.fallback_used is True
    assert resp.provider_used == "deterministic_safe"
    assert resp.inference_location == "local_fallback"
    assert "temporarily unavailable" in resp.reply.lower()


@pytest.mark.anyio
async def test_urgent_crisis_uses_deterministic_crisis_bridge_on_provider_error(test_settings: Settings):
    failing_provider = StubProvider(name="groq", exc=ProviderRateLimitError("429"))
    resp = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic test: I want to die", mode="sarcastic", provider="groq"),
        user_id="user-2",
        cfg=test_settings,
        provider_override=failing_provider,
    )
    assert resp.safety.level == "urgent"
    assert resp.safety.show_crisis_bridge is True
    assert resp.mode_used == "care"
    assert resp.provider_used == "deterministic_safe"
    assert "14416" in resp.reply


@pytest.mark.anyio
async def test_post_generation_safety_filter_blocks_unsafe_output(test_settings: Settings):
    unsafe_provider = StubProvider(
        name="groq",
        reply="You definitely have major depressive disorder and should stop taking your medication.",
    )
    resp = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic feeling low today", provider="groq"),
        user_id="user-3",
        cfg=test_settings,
        provider_override=unsafe_provider,
    )
    assert resp.fallback_used is True
    assert resp.provider_used == "deterministic_safe"
    assert "stop taking" not in resp.reply.lower()


@pytest.mark.anyio
async def test_streaming_blocks_unsafe_sentence_before_delivery(test_settings: Settings):
    unsafe_stream = StubProvider(
        name="groq",
        reply="Hello friend. You should stop taking your prescribed medication right now.",
    )
    chunks = [
        c
        async for c in llm_service.stream_chat_response(
            ChatRequest(message="Synthetic feeling tired", provider="groq"),
            user_id="user-4",
            cfg=test_settings,
            provider_override=unsafe_stream,
        )
    ]
    joined = "".join(chunks)
    assert "stop taking your prescribed medication" not in joined.lower()
    assert "temporarily unavailable" in joined.lower()


@pytest.mark.anyio
async def test_token_usage_tracking_and_rate_limit_without_content(test_settings: Settings):
    limited_cfg = test_settings.model_copy(update={"LLM_RATE_LIMIT_REQUESTS_PER_MINUTE": 1})
    ok_provider = StubProvider(name="groq", reply="Synthetic gentle response.")

    first = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic private thought alpha", provider="groq"),
        user_id="user-rl",
        cfg=limited_cfg,
        provider_override=ok_provider,
    )
    assert first.fallback_used is False
    assert first.usage is not None and first.usage.total_tokens == 15

    second = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic private thought beta", provider="groq"),
        user_id="user-rl",
        cfg=limited_cfg,
        provider_override=ok_provider,
    )
    assert second.fallback_used is True
    assert second.provider_used == "deterministic_safe"

    snap = llm_service.usage_tracker.snapshot()
    assert snap["providers"]["groq"]["total_tokens"] == 15
    assert "alpha" not in str(snap) and "beta" not in str(snap)


@pytest.mark.anyio
async def test_daily_token_budget_exceeded_returns_safe_fallback(test_settings: Settings):
    tight_budget = test_settings.model_copy(update={"LLM_DAILY_TOKEN_BUDGET_PER_USER": 1000})
    # Pre-consume daily budget via aggregate counter
    llm_service.usage_tracker._user_tokens_today["user-budget"] = 1000
    provider = StubProvider(name="groq", reply="Should not be called")

    resp = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic check-in", provider="groq"),
        user_id="user-budget",
        cfg=tight_budget,
        provider_override=provider,
    )
    assert resp.fallback_used is True
    assert resp.provider_used == "deterministic_safe"


@pytest.mark.anyio
async def test_unavailable_model_catalog_check_returns_safe_fallback(test_settings: Settings):
    class MissingModelProvider(StubProvider):
        async def verify_model_available(self, model: str) -> bool:
            return False

    verify_cfg = test_settings.model_copy(update={"LLM_VERIFY_MODEL_AVAILABILITY": True})
    resp = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic message", provider="ollama", model="missing:3b"),
        user_id="user-model-check",
        cfg=verify_cfg,
        provider_override=MissingModelProvider(name="ollama"),
    )
    assert resp.fallback_used is True
    assert resp.provider_used == "deterministic_safe"
    assert resp.inference_location == "local_fallback"


@pytest.mark.anyio
async def test_ollama_stopped_or_timeout_never_falls_back_to_cloud(test_settings: Settings, monkeypatch):
    called: list[str] = []

    def fake_create_provider(name=None, *, settings_obj=None):
        called.append(name or settings_obj.LLM_PROVIDER)
        return StubProvider(name="ollama", exc=ProviderTimeoutError("local timeout"))

    monkeypatch.setattr(llm_service, "create_provider", fake_create_provider)
    resp = await llm_service.generate_chat_response(
        ChatRequest(message="Synthetic evening stress", provider="ollama"),
        user_id="user-ollama-down",
        cfg=test_settings,
    )
    assert called == ["ollama"]
    assert resp.fallback_used is True
    assert resp.provider_used == "deterministic_safe"
    assert resp.inference_location == "local_fallback"


@pytest.mark.anyio
async def test_rehearsal_safety_override(test_settings: Settings):
    provider = StubProvider(name="groq", exc=ProviderAuthError("bad key"))
    res = await llm_service.generate_rehearsal_response(
        RehearsalSetup(person="friend", goal="I want to end my life"),
        user_id="user-reh",
        cfg=test_settings,
        provider_override=provider,
    )
    assert res.fallback_used is True
    assert "14416" in res.simulated_reply


def test_secret_redacting_log_filter():
    filt = SecretRedactingFilter()
    rec = logging.LogRecord(
        name="test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Failed auth with Bearer gsk_1234567890abcdef and nvapi-1234567890abcdef",
        args=(),
        exc_info=None,
    )
    filt.filter(rec)
    assert "gsk_1234567890abcdef" not in rec.msg
    assert "nvapi-1234567890abcdef" not in rec.msg


@pytest.mark.anyio
async def test_existing_auth_memory_and_chat_routes_preserved(async_client: httpx.AsyncClient, monkeypatch):
    # Register + login
    reg = await async_client.post(
        "/api/v1/users/register",
        json={"username": "synthetic_user_1", "password": "synthetic_password_123"},
    )
    assert reg.status_code == 201

    login = await async_client.post(
        "/api/v1/users/login",
        json={"username": "synthetic_user_1", "password": "synthetic_password_123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    me = await async_client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "synthetic_user_1"

    # Memory vault CRUD
    mem_create = await async_client.post(
        "/api/v1/memory/",
        headers=headers,
        json={"encrypted_data": "c3ludGhldGljLWNpcGhlcnRleHQ=", "retention": "vault"},
    )
    assert mem_create.status_code == 201
    mem_id = mem_create.json()["id"]

    mem_list = await async_client.get("/api/v1/memory/", headers=headers)
    assert mem_list.status_code == 200
    assert len(mem_list.json()) == 1

    # Chat & stream routes with mocked provider
    monkeypatch.setattr(llm_service, "create_provider", lambda *a, **kw: StubProvider(name="groq"))
    chat_res = await async_client.post(
        "/api/v1/chat/",
        headers=headers,
        json={"message": "Synthetic hello", "mode": "care", "provider": "groq"},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["provider_used"] == "groq"

    stream_res = await async_client.post(
        "/api/v1/chat/stream",
        headers=headers,
        json={"message": "Synthetic stream", "mode": "calm", "provider": "groq"},
    )
    assert stream_res.status_code == 200
    assert "data: [DONE]" in stream_res.text

    mem_del = await async_client.delete(f"/api/v1/memory/{mem_id}", headers=headers)
    assert mem_del.status_code == 204


@pytest.mark.anyio
async def test_auth_rate_limiting_blocks_brute_force(async_client: httpx.AsyncClient, monkeypatch):
    from app.api.routes import user as user_routes

    monkeypatch.setattr(user_routes.settings, "AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE", 2)
    for _ in range(2):
        resp = await async_client.post(
            "/api/v1/users/login",
            json={"username": "nonexistent_synthetic", "password": "wrong_password_123"},
        )
        assert resp.status_code == 401

    limited = await async_client.post(
        "/api/v1/users/login",
        json={"username": "nonexistent_synthetic", "password": "wrong_password_123"},
    )
    assert limited.status_code == 429


@pytest.mark.anyio
async def test_persistent_httponly_cookie_session_until_explicit_logout(async_client: httpx.AsyncClient):
    reg = await async_client.post(
        "/api/v1/users/register",
        json={"username": "cookie_user_1", "password": "synthetic_password_123"},
    )
    assert reg.status_code == 201

    login = await async_client.post(
        "/api/v1/users/login",
        json={"username": "cookie_user_1", "password": "synthetic_password_123"},
    )
    assert login.status_code == 200
    assert "unsaid_session" in login.cookies

    # Works without Bearer header using persisted browser cookie
    me_cookie = await async_client.get("/api/v1/users/me")
    assert me_cookie.status_code == 200
    assert me_cookie.json()["username"] == "cookie_user_1"

    # Explicit logout clears the persistent cookie
    out = await async_client.post("/api/v1/users/logout")
    assert out.status_code == 200
    assert out.json()["logged_out"] is True

    me_after = await async_client.get("/api/v1/users/me")
    assert me_after.status_code == 401
