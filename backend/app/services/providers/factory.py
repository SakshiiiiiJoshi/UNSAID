"""Provider factory enforcing application-level provider and privacy restrictions."""

from __future__ import annotations

from app.core.config import Settings, settings as default_settings
from app.services.providers.base import BaseLLMProvider, ProviderPolicyError, ProviderUnavailableError
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.groq_provider import GroqProvider
from app.services.providers.nvidia_provider import NvidiaProvider
from app.services.providers.ollama_provider import OllamaProvider

PROVIDER_ALIASES = {
    "nemotron": "nvidia",
    "local": "ollama",
}


def normalize_provider_name(name: str | None, settings_obj: Settings) -> str:
    raw = (name or settings_obj.LLM_PROVIDER).strip().lower()
    return PROVIDER_ALIASES.get(raw, raw)


def create_provider(
    provider_name: str | None = None,
    *,
    settings_obj: Settings | None = None,
) -> BaseLLMProvider:
    """Instantiate the explicitly selected provider without silent cross-cloud fallback."""
    cfg = settings_obj or default_settings
    resolved = normalize_provider_name(provider_name, cfg)

    if resolved not in cfg.ALLOWED_LLM_PROVIDERS:
        raise ProviderPolicyError(f"Provider '{resolved}' is disabled by application policy")

    if resolved == "gemini":
        provider: BaseLLMProvider = GeminiProvider(
            api_key=cfg.GEMINI_API_KEY,
            default_model=cfg.GEMINI_MODEL,
            classifier_model=cfg.GEMINI_CLASSIFIER_MODEL,
            timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
            max_retries=cfg.LLM_MAX_RETRIES,
            retry_backoff_seconds=cfg.LLM_RETRY_BACKOFF_SECONDS,
            temperature=cfg.LLM_TEMPERATURE,
        )
    elif resolved == "groq":
        provider = GroqProvider(
            api_key=cfg.GROQ_API_KEY,
            base_url=cfg.GROQ_BASE_URL,
            default_model=cfg.GROQ_MODEL,
            classifier_model=cfg.GROQ_CLASSIFIER_MODEL,
            timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
            max_retries=cfg.LLM_MAX_RETRIES,
            retry_backoff_seconds=cfg.LLM_RETRY_BACKOFF_SECONDS,
            temperature=cfg.LLM_TEMPERATURE,
        )
    elif resolved == "nvidia":
        provider = NvidiaProvider(
            api_key=cfg.NVIDIA_API_KEY,
            base_url=cfg.NVIDIA_BASE_URL,
            default_model=cfg.NVIDIA_MODEL,
            classifier_model=cfg.NVIDIA_CLASSIFIER_MODEL,
            timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
            max_retries=cfg.LLM_MAX_RETRIES,
            retry_backoff_seconds=cfg.LLM_RETRY_BACKOFF_SECONDS,
            temperature=cfg.LLM_TEMPERATURE,
        )
    elif resolved == "ollama":
        provider = OllamaProvider(
            enabled=cfg.OLLAMA_ENABLED,
            base_url=cfg.OLLAMA_BASE_URL,
            default_model=cfg.OLLAMA_MODEL,
            classifier_model=cfg.OLLAMA_CLASSIFIER_MODEL,
            num_ctx=cfg.OLLAMA_NUM_CTX,
            max_output_tokens=cfg.OLLAMA_MAX_OUTPUT_TOKENS,
            timeout_seconds=cfg.OLLAMA_TIMEOUT_SECONDS,
            max_retries=cfg.LLM_MAX_RETRIES,
            retry_backoff_seconds=cfg.LLM_RETRY_BACKOFF_SECONDS,
            temperature=cfg.LLM_TEMPERATURE,
            top_p=cfg.OLLAMA_TOP_P,
            top_k=cfg.OLLAMA_TOP_K,
            repeat_penalty=cfg.OLLAMA_REPEAT_PENALTY,
            repeat_last_n=cfg.OLLAMA_REPEAT_LAST_N,
            think=cfg.OLLAMA_THINK,
        )
    else:
        raise ProviderUnavailableError(f"Unknown LLM provider '{resolved}'")

    if not cfg.ALLOW_CLOUD_PROVIDERS and provider.inference_location == "cloud":
        raise ProviderPolicyError(
            f"Cloud provider '{provider.name}' is blocked when ALLOW_CLOUD_PROVIDERS=False"
        )

    return provider
