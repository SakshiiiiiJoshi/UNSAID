"""Optional local Ollama provider (on-device, localhost-only, no API key required)."""

from __future__ import annotations

import json
import re
import time
from typing import Any, AsyncIterator
from urllib.parse import urlparse

import httpx

from app.schemas.chat import ChatMessage
from app.services.providers.base import (
    BaseLLMProvider,
    ProviderPolicyError,
    ProviderResponse,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    TokenUsage,
    T,
    build_openai_messages,
    parse_structured_json,
)

LOCALHOST_HOSTS = {"127.0.0.1", "localhost", "::1"}


def ensure_localhost_url(base_url: str) -> str:
    """Enforce that Ollama traffic never leaves localhost."""
    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in LOCALHOST_HOSTS:
        raise ProviderPolicyError("Ollama base_url must target localhost only")
    return base_url.rstrip("/")


_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _strip_think_blocks(text: str) -> str:
    """Remove accidental reasoning tags without altering conversational prose."""
    return _THINK_BLOCK_RE.sub("", text).strip()


def _extract_ollama_usage(data: dict[str, Any]) -> TokenUsage:
    prompt_tokens = int(data.get("prompt_eval_count") or 0)
    completion_tokens = int(data.get("eval_count") or 0)
    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
    )


class OllamaProvider(BaseLLMProvider):
    """Optional local Ollama provider with zero API key requirement."""

    name = "ollama"
    inference_location = "on_device"

    def __init__(
        self,
        *,
        enabled: bool = True,
        base_url: str = "http://127.0.0.1:11434",
        default_model: str = "qwen2.5:3b",
        classifier_model: str | None = None,
        num_ctx: int = 4096,
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
        max_retries: int = 1,
        retry_backoff_seconds: float = 0.5,
        temperature: float = 0.65,
        top_p: float = 0.9,
        top_k: int = 40,
        repeat_penalty: float = 1.18,
        repeat_last_n: int = 128,
        think: bool | None = False,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            default_model=default_model,
            classifier_model=classifier_model or default_model,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            retry_backoff_seconds=retry_backoff_seconds,
            temperature=temperature,
        )
        self.enabled = enabled
        self.base_url = ensure_localhost_url(base_url)
        self.num_ctx = num_ctx
        self.max_output_tokens = max_output_tokens
        self.top_p = top_p
        self.top_k = top_k
        self.repeat_penalty = repeat_penalty
        self.repeat_last_n = repeat_last_n
        self.think = think
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.base_url)

    def _build_client(self) -> tuple[httpx.AsyncClient, bool]:
        if self._http_client is not None:
            return self._http_client, False
        return httpx.AsyncClient(timeout=httpx.Timeout(self.timeout_seconds)), True

    def _build_options(self, *, max_tokens: int, temperature: float) -> dict[str, Any]:
        return {
            "temperature": temperature,
            "top_p": self.top_p,
            "top_k": self.top_k,
            "repeat_penalty": self.repeat_penalty,
            "repeat_last_n": self.repeat_last_n,
            "num_ctx": self.num_ctx,
            "num_predict": min(max_tokens, self.max_output_tokens),
        }

    async def verify_model_available(self, model: str) -> bool:
        if not self.is_configured:
            return False
        if self._cached_models is None:
            self._cached_models = await self.list_models()
        if not self._cached_models:
            return False
        candidates = {model}
        if ":" not in model:
            candidates.add(f"{model}:latest")
        return any(c in self._cached_models for c in candidates)

    async def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        client, should_close = self._build_client()
        url = f"{self.base_url}/api/chat"
        try:
            response = await client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("ollama request timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(f"ollama unreachable: {type(exc).__name__}") from exc
        finally:
            if should_close:
                await client.aclose()

        if response.status_code == 404:
            raise ProviderUnavailableError("ollama model or endpoint unavailable (HTTP 404)")
        if response.status_code >= 400:
            raise ProviderUnavailableError(f"ollama error (HTTP {response.status_code})")

        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderResponseError("ollama returned invalid JSON") from exc

        if not isinstance(data, dict):
            raise ProviderResponseError("ollama returned malformed payload")
        return data

    async def _generate_once(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        user_message: str,
        model: str,
        max_tokens: int,
    ) -> ProviderResponse:
        started = time.perf_counter()
        payload = {
            "model": model,
            "messages": build_openai_messages(system_prompt, messages, user_message),
            "stream": False,
            "options": self._build_options(max_tokens=max_tokens, temperature=self.temperature),
        }
        if self.think is not None:
            payload["think"] = self.think
        data = await self._post_chat(payload)
        message = data.get("message")
        raw_content = message.get("content") if isinstance(message, dict) else None
        content = _strip_think_blocks(raw_content) if isinstance(raw_content, str) else None
        if not isinstance(content, str) or not content.strip():
            raise ProviderResponseError("ollama returned empty message content")

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return ProviderResponse(
            text=content,
            provider=self.name,
            model=model,
            inference_location=self.inference_location,
            usage=_extract_ollama_usage(data),
            latency_ms=latency_ms,
        )

    async def _stream_once(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        user_message: str,
        model: str,
        max_tokens: int,
    ) -> AsyncIterator[str]:
        client, should_close = self._build_client()
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model,
            "messages": build_openai_messages(system_prompt, messages, user_message),
            "stream": True,
            "options": self._build_options(max_tokens=max_tokens, temperature=self.temperature),
        }
        if self.think is not None:
            payload["think"] = self.think
        try:
            async with client.stream("POST", url, json=payload) as response:
                if response.status_code == 404:
                    raise ProviderUnavailableError("ollama model unavailable (HTTP 404)")
                if response.status_code >= 400:
                    raise ProviderUnavailableError(f"ollama stream error (HTTP {response.status_code})")
                in_think = False
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk_data = json.loads(line)
                    except ValueError as exc:
                        raise ProviderResponseError("ollama malformed NDJSON chunk") from exc
                    message = chunk_data.get("message") if isinstance(chunk_data, dict) else None
                    content = message.get("content") if isinstance(message, dict) else None
                    if isinstance(content, str) and content:
                        if "<think>" in content:
                            in_think = True
                            content = content.split("<think>", 1)[0]
                        if "</think>" in content:
                            in_think = False
                            content = content.split("</think>", 1)[1]
                        if not in_think and content:
                            yield content
                    if isinstance(chunk_data, dict) and chunk_data.get("done") is True:
                        break
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("ollama stream timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(f"ollama stream unreachable: {type(exc).__name__}") from exc
        finally:
            if should_close:
                await client.aclose()

    async def _classify_once(
        self,
        *,
        system_prompt: str,
        user_message: str,
        schema_model: type[T],
        model: str,
        max_tokens: int,
    ) -> tuple[T, TokenUsage]:
        payload = {
            "model": model,
            "messages": build_openai_messages(system_prompt, [], user_message),
            "format": "json",
            "stream": False,
            "options": self._build_options(max_tokens=max_tokens, temperature=0.0),
        }
        data = await self._post_chat(payload)
        message = data.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ProviderResponseError("ollama returned empty structured response")
        return parse_structured_json(content, schema_model), _extract_ollama_usage(data)

    async def list_models(self) -> list[str]:
        if not self.is_configured:
            return []
        client, should_close = self._build_client()
        url = f"{self.base_url}/api/tags"
        try:
            response = await client.get(url)
            if response.status_code >= 400:
                raise ProviderUnavailableError(f"ollama tags error (HTTP {response.status_code})")
            data = response.json()
            models = data.get("models", []) if isinstance(data, dict) else []
            return [m["name"] for m in models if isinstance(m, dict) and isinstance(m.get("name"), str)]
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("ollama model list timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError("ollama unreachable for model listing") from exc
        finally:
            if should_close:
                await client.aclose()
