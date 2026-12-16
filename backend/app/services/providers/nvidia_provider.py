"""NVIDIA NIM OpenAI-compatible LLM provider for Nemotron models."""

import httpx

from app.services.providers.base import OpenAICompatibleProvider


class NvidiaProvider(OpenAICompatibleProvider):
    """NVIDIA NIM provider with configurable Nemotron model identifier."""

    inference_location = "cloud"

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str = "https://integrate.api.nvidia.com/v1",
        default_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b",
        classifier_model: str | None = None,
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        temperature: float = 0.6,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            name="nvidia",
            base_url=base_url,
            api_key=api_key,
            default_model=default_model,
            classifier_model=classifier_model or default_model,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            retry_backoff_seconds=retry_backoff_seconds,
            temperature=temperature,
            http_client=http_client,
        )
