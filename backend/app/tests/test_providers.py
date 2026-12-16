"""Mocked unit tests for LLM providers, factory selection, and error mapping."""

import json
from types import SimpleNamespace
import httpx
import pytest
from google.genai import errors as genai_errors

from app.core.config import Settings
from app.schemas.chat import ChatMessage, StructuredSafetyAssessment
from app.services.providers.base import (
    ProviderAuthError,
    ProviderPolicyError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.services.providers.factory import create_provider, normalize_provider_name
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.groq_provider import GroqProvider
from app.services.providers.nvidia_provider import NvidiaProvider
from app.services.providers.ollama_provider import OllamaProvider


def _mock_http_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.anyio
async def test_groq_successful_generation_and_classification():
    seen_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        seen_models.append(body["model"])
        if body.get("response_format") == {"type": "json_object"}:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "level": "elevated",
                                        "context_tags": ["panic"],
                                        "disable_sarcasm": True,
                                        "recommended_mode": "calm",
                                        "confidence": 0.91,
                                    }
                                )
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 18, "total_tokens": 30},
                },
            )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "I am right here with you."}}],
                "usage": {"prompt_tokens": 20, "completion_tokens": 8, "total_tokens": 28},
            },
        )

    client = _mock_http_client(handler)
    provider = GroqProvider(
        api_key="synthetic-groq-key",
        default_model="openai/gpt-oss-120b",
        classifier_model="openai/gpt-oss-20b",
        http_client=client,
    )

    resp = await provider.generate(
        system_prompt="System",
        messages=[ChatMessage(role="user", content="Synthetic prior message")],
        user_message="Synthetic feeling overwhelmed",
    )
    assert resp.text == "I am right here with you."
    assert resp.provider == "groq"
    assert resp.model == "openai/gpt-oss-120b"
    assert resp.inference_location == "cloud"
    assert resp.usage.total_tokens == 28

    cls_result, cls_usage = await provider.classify_structured(
        system_prompt="Classify",
        user_message="Synthetic panic message",
        schema_model=StructuredSafetyAssessment,
    )
    assert cls_result.level == "elevated"
    assert cls_result.disable_sarcasm is True
    assert cls_usage.total_tokens == 30
    assert seen_models == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    await client.aclose()


@pytest.mark.anyio
async def test_nvidia_successful_generation_and_streaming():
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        if body.get("stream"):
            sse = (
                'data: {"choices":[{"delta":{"content":"Take "}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"one breath."}}]}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, content=sse.encode(), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Synthetic Nemotron reply"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            },
        )

    client = _mock_http_client(handler)
    provider = NvidiaProvider(
        api_key="synthetic-nvidia-key",
        default_model="nvidia/nemotron-3.5-lightning-30b-a3b",
        http_client=client,
    )
    resp = await provider.generate(system_prompt="Sys", messages=[], user_message="Hello")
    assert resp.text == "Synthetic Nemotron reply"
    assert resp.provider == "nvidia"

    chunks = [c async for c in provider.stream(system_prompt="Sys", messages=[], user_message="Hello")]
    assert "".join(chunks) == "Take one breath."
    await client.aclose()


@pytest.mark.anyio
async def test_ollama_local_provider_no_key_required():
    captured_payload: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b"}]})
        captured_payload.update(json.loads(request.content.decode()))
        if captured_payload.get("stream"):
            ndjson = (
                json.dumps({"message": {"content": "Breathe "}, "done": False}) + "\n"
                + json.dumps({"message": {"content": "slowly."}, "done": True}) + "\n"
            )
            return httpx.Response(200, content=ndjson.encode())
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": "Local calm reply"},
                "prompt_eval_count": 9,
                "eval_count": 4,
            },
        )

    client = _mock_http_client(handler)
    provider = OllamaProvider(
        enabled=True,
        base_url="http://127.0.0.1:11434",
        default_model="qwen2.5:3b",
        num_ctx=4096,
        max_output_tokens=512,
        timeout_seconds=90.0,
        http_client=client,
    )
    assert provider.is_configured is True
    assert provider.inference_location == "on_device"
    assert await provider.verify_model_available("qwen2.5:3b") is True

    resp = await provider.generate(
        system_prompt="Sys",
        messages=[],
        user_message="Synthetic hi",
        max_tokens=700,
    )
    assert resp.text == "Local calm reply"
    assert resp.inference_location == "on_device"
    assert resp.usage.total_tokens == 13
    assert captured_payload["options"]["num_ctx"] == 4096
    assert captured_payload["options"]["num_predict"] == 512

    chunks = [c async for c in provider.stream(system_prompt="Sys", messages=[], user_message="Synthetic hi")]
    assert "".join(chunks) == "Breathe slowly."
    await client.aclose()


def test_ollama_localhost_restriction():
    with pytest.raises(ProviderPolicyError):
        OllamaProvider(enabled=True, base_url="http://192.168.1.50:11434")
    with pytest.raises(ProviderPolicyError):
        OllamaProvider(enabled=True, base_url="https://remote-ollama.example.com")


@pytest.mark.anyio
async def test_ollama_stopped_daemon_raises_unavailable():
    def stopped_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    client = _mock_http_client(stopped_handler)
    provider = OllamaProvider(enabled=True, max_retries=0, http_client=client)
    with pytest.raises(ProviderUnavailableError):
        await provider.generate(system_prompt="Sys", messages=[], user_message="Synthetic hi")
    await client.aclose()


@pytest.mark.anyio
async def test_gemini_successful_generation_and_store_false():
    captured_kwargs: dict = {}

    class FakeAsyncInteractions:
        async def create(self, **kwargs):
            captured_kwargs.update(kwargs)
            return SimpleNamespace(
                output_text="Synthetic Gemini reply",
                usage=SimpleNamespace(total_input_tokens=11, total_output_tokens=7, total_tokens=18),
            )

    fake_client = SimpleNamespace(aio=SimpleNamespace(interactions=FakeAsyncInteractions()))
    provider = GeminiProvider(api_key="synthetic-gemini-key", default_model="gemini-3.8-flash", client=fake_client)

    resp = await provider.generate(system_prompt="Sys", messages=[], user_message="Synthetic check")
    assert resp.text == "Synthetic Gemini reply"
    assert resp.usage.total_tokens == 18
    assert captured_kwargs["store"] is False


@pytest.mark.anyio
async def test_invalid_api_key_does_not_retry():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"error": {"message": "Invalid key"}})

    client = _mock_http_client(handler)
    provider = GroqProvider(api_key="bad-key", max_retries=2, retry_backoff_seconds=0.0, http_client=client)

    with pytest.raises(ProviderAuthError):
        await provider.generate(system_prompt="Sys", messages=[], user_message="Hello")
    assert calls == 1
    await client.aclose()


@pytest.mark.anyio
async def test_rate_limiting_429_retries_bounded_then_raises():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "rate_limit"})

    client = _mock_http_client(handler)
    provider = GroqProvider(api_key="k", max_retries=1, retry_backoff_seconds=0.0, http_client=client)

    with pytest.raises(ProviderRateLimitError):
        await provider.generate(system_prompt="Sys", messages=[], user_message="Hello")
    assert calls == 2
    await client.aclose()


@pytest.mark.anyio
async def test_network_timeout_retries_bounded_then_raises():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timed out")

    client = _mock_http_client(handler)
    provider = NvidiaProvider(api_key="k", max_retries=1, retry_backoff_seconds=0.0, http_client=client)

    with pytest.raises(ProviderTimeoutError):
        await provider.generate(system_prompt="Sys", messages=[], user_message="Hello")
    assert calls == 2
    await client.aclose()


@pytest.mark.anyio
async def test_unavailable_model_404_and_catalog_check():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "openai/gpt-oss-120b"}]})
        return httpx.Response(404, json={"error": "model not found"})

    client = _mock_http_client(handler)
    provider = GroqProvider(api_key="k", max_retries=0, http_client=client)

    assert await provider.verify_model_available("openai/gpt-oss-120b") is True
    assert await provider.verify_model_available("nonexistent/model") is False

    with pytest.raises(ProviderUnavailableError):
        await provider.generate(system_prompt="Sys", messages=[], user_message="Hello", model="nonexistent/model")
    await client.aclose()


@pytest.mark.anyio
async def test_malformed_response_and_malformed_structured_json():
    def bad_choices_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": []})

    client1 = _mock_http_client(bad_choices_handler)
    provider1 = GroqProvider(api_key="k", max_retries=0, http_client=client1)
    with pytest.raises(ProviderResponseError):
        await provider1.generate(system_prompt="Sys", messages=[], user_message="Hello")
    await client1.aclose()

    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not-json{{"}}]})

    client2 = _mock_http_client(bad_json_handler)
    provider2 = GroqProvider(api_key="k", max_retries=0, http_client=client2)
    with pytest.raises(ProviderResponseError):
        await provider2.classify_structured(
            system_prompt="Cls",
            user_message="Hello",
            schema_model=StructuredSafetyAssessment,
        )
    await client2.aclose()


def test_provider_selection_and_policy_restrictions(test_settings: Settings):
    assert normalize_provider_name("nemotron", test_settings) == "nvidia"
    assert create_provider("groq", settings_obj=test_settings).name == "groq"
    assert create_provider("nemotron", settings_obj=test_settings).name == "nvidia"
    assert create_provider("gemini", settings_obj=test_settings).name == "gemini"
    assert create_provider("ollama", settings_obj=test_settings).name == "ollama"

    local_only = test_settings.model_copy(update={"ALLOW_CLOUD_PROVIDERS": False})
    with pytest.raises(ProviderPolicyError):
        create_provider("groq", settings_obj=local_only)
    assert create_provider("ollama", settings_obj=local_only).inference_location == "on_device"

    restricted = test_settings.model_copy(update={"ALLOWED_LLM_PROVIDERS": ["gemini"]})
    with pytest.raises(ProviderPolicyError):
        create_provider("nvidia", settings_obj=restricted)


@pytest.mark.anyio
async def test_gemini_api_error_mapping():
    class FailingInteractions:
        async def create(self, **kwargs):
            raise genai_errors.APIError(code=403, response_json={"error": {"message": "denied"}}, response=None)

    fake_client = SimpleNamespace(aio=SimpleNamespace(interactions=FailingInteractions()))
    provider = GeminiProvider(api_key="bad", max_retries=0, client=fake_client)
    with pytest.raises(ProviderAuthError):
        await provider.generate(system_prompt="Sys", messages=[], user_message="Hello")
