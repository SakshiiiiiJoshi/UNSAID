"""Common LLM provider interface, typed errors, and shared OpenAI-compatible HTTP transport."""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass, field
import json
import re
import time
from typing import Any, AsyncIterator, Literal, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger
from app.schemas.chat import ChatMessage

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

InferenceLocation = Literal["cloud", "on_device"]


class ProviderError(Exception):
    """Base exception for all LLM provider failures."""


class ProviderAuthError(ProviderError):
    """Raised when provider rejects credentials (401/403)."""


class ProviderRateLimitError(ProviderError):
    """Raised when provider enforces rate limits (429)."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class ProviderTimeoutError(ProviderError):
    """Raised when a provider call exceeds the configured timeout."""


class ProviderUnavailableError(ProviderError):
    """Raised when provider or requested model is unavailable/unconfigured."""


class ProviderResponseError(ProviderError):
    """Raised when provider returns an empty or malformed response."""


class ProviderPolicyError(ProviderError):
    """Raised when application policy forbids the requested provider or usage."""


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass(frozen=True)
class ProviderResponse:
    text: str
    provider: str
    model: str
    inference_location: InferenceLocation
    usage: TokenUsage = field(default_factory=TokenUsage)
    latency_ms: float = 0.0


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def parse_structured_json(raw_text: str, schema_model: type[T]) -> T:
    """Parse raw model output into a validated Pydantic model."""
    if not raw_text or not raw_text.strip():
        raise ProviderResponseError("Empty structured response from provider")
    cleaned = _strip_json_fences(raw_text)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ProviderResponseError("Malformed JSON in structured response") from exc
    try:
        return schema_model.model_validate(payload)
    except ValidationError as exc:
        raise ProviderResponseError("Structured response failed schema validation") from exc


def build_openai_messages(
    system_prompt: str,
    messages: list[ChatMessage],
    user_message: str,
    *,
    max_history: int = 20,
) -> list[dict[str, str]]:
    """Build OpenAI-compatible role-separated chat messages."""
    formatted: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for msg in messages[-max_history:]:
        role = msg.role if msg.role in ("user", "assistant") else "user"
        formatted.append({"role": role, "content": msg.content})
    formatted.append({"role": "user", "content": user_message})
    return formatted


class BaseLLMProvider(ABC):
    """Abstract asynchronous LLM provider contract."""

    name: str
    inference_location: InferenceLocation = "cloud"

    def __init__(
        self,
        *,
        default_model: str,
        classifier_model: str | None = None,
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        temperature: float = 0.6,
    ) -> None:
        self.default_model = default_model
        self.classifier_model = classifier_model or default_model
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.temperature = temperature
        self._cached_models: list[str] | None = None

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if the provider has required credentials/config."""

    @abstractmethod
    async def _generate_once(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        user_message: str,
        model: str,
        max_tokens: int,
    ) -> ProviderResponse:
        """Execute one non-streaming generation request."""

    @abstractmethod
    async def _stream_once(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        user_message: str,
        model: str,
        max_tokens: int,
    ) -> AsyncIterator[str]:
        """Execute one streaming generation request."""
        if False:  # pragma: no cover
            yield ""

    @abstractmethod
    async def _classify_once(
        self,
        *,
        system_prompt: str,
        user_message: str,
        schema_model: type[T],
        model: str,
        max_tokens: int,
    ) -> tuple[T, TokenUsage]:
        """Execute one structured JSON classification request."""

    async def list_models(self) -> list[str]:
        """Return available model identifiers when supported."""
        return []

    async def verify_model_available(self, model: str) -> bool:
        """Verify model identifier against provider's model catalog if available."""
        if not self.is_configured:
            return False
        if self._cached_models is None:
            self._cached_models = await self.list_models()
        if not self._cached_models:
            return True
        normalized = model.removeprefix("models/")
        available = {m.removeprefix("models/") for m in self._cached_models}
        return normalized in available

    async def _run_with_retry(self, fn, *args, **kwargs):
        """Run a provider coroutine with bounded retries on transient errors only."""
        attempts = self.max_retries + 1
        for attempt in range(attempts):
            try:
                return await fn(*args, **kwargs)
            except (ProviderAuthError, ProviderPolicyError, ProviderResponseError):
                raise
            except ProviderRateLimitError as exc:
                if attempt >= self.max_retries:
                    raise
                delay = min(
                    exc.retry_after if exc.retry_after is not None else self.retry_backoff_seconds * (2**attempt),
                    2.0,
                )
                await asyncio.sleep(delay)
            except (ProviderTimeoutError, ProviderUnavailableError):
                if attempt >= self.max_retries:
                    raise
                await asyncio.sleep(self.retry_backoff_seconds * (2**attempt))

    async def generate(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        user_message: str,
        model: str | None = None,
        max_tokens: int = 700,
    ) -> ProviderResponse:
        if not self.is_configured:
            raise ProviderUnavailableError(f"Provider '{self.name}' is not configured")
        target_model = model or self.default_model
        return await self._run_with_retry(
            self._generate_once,
            system_prompt=system_prompt,
            messages=messages,
            user_message=user_message,
            model=target_model,
            max_tokens=max_tokens,
        )

    async def stream(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        user_message: str,
        model: str | None = None,
        max_tokens: int = 700,
    ) -> AsyncIterator[str]:
        if not self.is_configured:
            raise ProviderUnavailableError(f"Provider '{self.name}' is not configured")
        target_model = model or self.default_model
        async for chunk in self._stream_once(
            system_prompt=system_prompt,
            messages=messages,
            user_message=user_message,
            model=target_model,
            max_tokens=max_tokens,
        ):
            yield chunk

    async def classify_structured(
        self,
        *,
        system_prompt: str,
        user_message: str,
        schema_model: type[T],
        model: str | None = None,
        max_tokens: int = 256,
    ) -> tuple[T, TokenUsage]:
        if not self.is_configured:
            raise ProviderUnavailableError(f"Provider '{self.name}' is not configured")
        target_model = model or self.classifier_model
        return await self._run_with_retry(
            self._classify_once,
            system_prompt=system_prompt,
            user_message=user_message,
            schema_model=schema_model,
            model=target_model,
            max_tokens=max_tokens,
        )


def _map_http_status_error(provider: str, status_code: int, headers: httpx.Headers | None = None) -> ProviderError:
    if status_code in (401, 403):
        return ProviderAuthError(f"{provider} authentication failed (HTTP {status_code})")
    if status_code == 429:
        retry_after: float | None = None
        if headers and "retry-after" in headers:
            try:
                retry_after = float(headers["retry-after"])
            except ValueError:
                retry_after = None
        return ProviderRateLimitError(f"{provider} rate limit exceeded (HTTP 429)", retry_after=retry_after)
    if status_code == 404:
        return ProviderUnavailableError(f"{provider} model or endpoint unavailable (HTTP 404)")
    if status_code >= 500:
        return ProviderUnavailableError(f"{provider} server error (HTTP {status_code})")
    return ProviderResponseError(f"{provider} rejected request (HTTP {status_code})")


def _extract_openai_usage(data: dict[str, Any]) -> TokenUsage:
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return TokenUsage()
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or 0)
    total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )


def _extract_openai_text(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ProviderResponseError("Malformed response: missing choices")
    first = choices[0]
    if not isinstance(first, dict):
        raise ProviderResponseError("Malformed response: invalid choice entry")
    message = first.get("message")
    if not isinstance(message, dict):
        raise ProviderResponseError("Malformed response: missing message object")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ProviderResponseError("Malformed response: empty message content")
    return content


class OpenAICompatibleProvider(BaseLLMProvider):
    """Shared async HTTP implementation for OpenAI-compatible chat APIs."""

    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        api_key: str | None,
        default_model: str,
        classifier_model: str | None = None,
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        temperature: float = 0.6,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            default_model=default_model,
            classifier_model=classifier_model,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            retry_backoff_seconds=retry_backoff_seconds,
            temperature=temperature,
        )
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _build_client(self) -> tuple[httpx.AsyncClient, bool]:
        if self._http_client is not None:
            return self._http_client, False
        return httpx.AsyncClient(timeout=httpx.Timeout(self.timeout_seconds)), True

    async def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        client, should_close = self._build_client()
        url = f"{self.base_url}/chat/completions"
        try:
            response = await client.post(url, json=payload, headers=self._headers())
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(f"{self.name} request timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(f"{self.name} network error: {type(exc).__name__}") from exc
        finally:
            if should_close:
                await client.aclose()

        if response.status_code >= 400:
            raise _map_http_status_error(self.name, response.status_code, response.headers)

        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderResponseError(f"{self.name} returned invalid JSON") from exc

        if not isinstance(data, dict):
            raise ProviderResponseError(f"{self.name} returned non-object JSON payload")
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
            "max_tokens": max_tokens,
            "temperature": self.temperature,
            "stream": False,
        }
        data = await self._post_chat(payload)
        text = _extract_openai_text(data)
        usage = _extract_openai_usage(data)
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return ProviderResponse(
            text=text,
            provider=self.name,
            model=model,
            inference_location=self.inference_location,
            usage=usage,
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
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": model,
            "messages": build_openai_messages(system_prompt, messages, user_message),
            "max_tokens": max_tokens,
            "temperature": self.temperature,
            "stream": True,
        }
        try:
            async with client.stream("POST", url, json=payload, headers=self._headers()) as response:
                if response.status_code >= 400:
                    raise _map_http_status_error(self.name, response.status_code, response.headers)
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    try:
                        event = json.loads(raw)
                    except ValueError as exc:
                        raise ProviderResponseError(f"{self.name} malformed SSE JSON chunk") from exc
                    choices = event.get("choices") if isinstance(event, dict) else None
                    if not isinstance(choices, list) or not choices:
                        continue
                    delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
                    if isinstance(delta, dict) and isinstance(delta.get("content"), str) and delta["content"]:
                        yield delta["content"]
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(f"{self.name} stream timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(f"{self.name} stream network error: {type(exc).__name__}") from exc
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
            "max_tokens": max_tokens,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        data = await self._post_chat(payload)
        text = _extract_openai_text(data)
        parsed = parse_structured_json(text, schema_model)
        return parsed, _extract_openai_usage(data)

    async def list_models(self) -> list[str]:
        if not self.is_configured:
            return []
        client, should_close = self._build_client()
        url = f"{self.base_url}/models"
        try:
            response = await client.get(url, headers=self._headers())
            if response.status_code >= 400:
                raise _map_http_status_error(self.name, response.status_code, response.headers)
            data = response.json()
            items = data.get("data", []) if isinstance(data, dict) else []
            return [m["id"] for m in items if isinstance(m, dict) and isinstance(m.get("id"), str)]
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(f"{self.name} model list timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(f"{self.name} model list network error") from exc
        finally:
            if should_close:
                await client.aclose()
