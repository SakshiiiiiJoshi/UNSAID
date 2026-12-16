"""Groq OpenAI-compatible LLM provider (free-tier zero-budget)."""

import httpx

from app.services.providers.base import OpenAICompatibleProvider


class GroqProvider(OpenAICompatibleProvider):
    """Groq provider using OpenAI-compatible endpoints.

    Verified candidates:
    - Primary conversation: openai/gpt-oss-120b
    - Classification: openai/gpt-oss-20b
    """

    inference_location = "cloud"

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str = "https://api.groq.com/openai/v1",
        default_model: str = "openai/gpt-oss-120b",
        classifier_model: str = "openai/gpt-oss-20b",
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        temperature: float = 0.6,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            name="groq",
            base_url=base_url,
            api_key=api_key,
            default_model=default_model,
            classifier_model=classifier_model,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            retry_backoff_seconds=retry_backoff_seconds,
            temperature=temperature,
            http_client=http_client,
        )
