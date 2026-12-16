from typing import List, Literal, Optional
from urllib.parse import urlparse
from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProviderName = Literal["gemini", "groq", "nvidia", "ollama"]
LOCALHOST_HOSTS = {"127.0.0.1", "localhost", "::1"}


class Settings(BaseSettings):
    PROJECT_NAME: str = "UNSAID API"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]
    SECRET_KEY: str = "CHANGE-ME-IN-PRODUCTION"  # Override via .env

    # Database — must use asyncpg driver for async FastAPI
    # Format: postgresql+asyncpg://user:password@host:port/dbname
    DATABASE_URL: str = "postgresql+asyncpg://unsaid:unsaid@localhost:5432/unsaid"

    # ── LLM Provider Selection & Restrictions ────────────────────────────────
    LLM_PROVIDER: LLMProviderName = "gemini"
    ALLOWED_LLM_PROVIDERS: List[LLMProviderName] = ["gemini", "groq", "nvidia", "ollama"]
    ALLOW_CLOUD_PROVIDERS: bool = True

    # ── Gemini (Google) ──────────────────────────────────────────────────────
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GEMINI_CLASSIFIER_MODEL: str = "gemini-3.8-flash"

    # ── Groq (OpenAI-compatible) ─────────────────────────────────────────────
    GROQ_API_KEY: Optional[str] = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_CLASSIFIER_MODEL: str = "openai/gpt-oss-20b"

    # ── NVIDIA NIM (OpenAI-compatible Nemotron) ──────────────────────────────
    NVIDIA_API_KEY: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("NVIDIA_API_KEY", "NEMOTRON_API_KEY"),
    )
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    NVIDIA_CLASSIFIER_MODEL: str = "nvidia/nemotron-3.5-lightning-30b-a3b"

    # ── Ollama (Optional local, no API key required) ─────────────────────────
    OLLAMA_ENABLED: bool = True
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"
    OLLAMA_CLASSIFIER_MODEL: str = "qwen2.5:3b"
    OLLAMA_NUM_CTX: int = Field(default=4096, ge=512, le=32768)
    OLLAMA_MAX_OUTPUT_TOKENS: int = Field(default=512, ge=64, le=4096)
    OLLAMA_TIMEOUT_SECONDS: float = Field(default=90.0, gt=0.0, le=600.0)

    @field_validator("OLLAMA_BASE_URL")
    @classmethod
    def _validate_ollama_localhost(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or (parsed.hostname or "").lower() not in LOCALHOST_HOSTS:
            raise ValueError("OLLAMA_BASE_URL must stay bound to localhost (127.0.0.1, localhost, or ::1)")
        return value.rstrip("/")

    # Reserved legacy key (unused)
    OPENAI_API_KEY: Optional[str] = None

    # ── Timeouts, Retries, Budgets & Rate Limits ─────────────────────────────
    LLM_TIMEOUT_SECONDS: float = Field(default=20.0, gt=0.0, le=120.0)
    LLM_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    LLM_RETRY_BACKOFF_SECONDS: float = Field(default=0.5, ge=0.0, le=10.0)
    LLM_MAX_INPUT_CHARS: int = Field(default=12000, ge=500, le=100000)
    LLM_MAX_OUTPUT_TOKENS: int = Field(default=700, ge=64, le=4096)
    LLM_CLASSIFIER_MAX_OUTPUT_TOKENS: int = Field(default=256, ge=64, le=1024)
    LLM_TEMPERATURE: float = Field(default=0.6, ge=0.0, le=1.5)

    LLM_RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=20, ge=1, le=600)
    LLM_DAILY_TOKEN_BUDGET_PER_USER: int = Field(default=50000, ge=1000, le=5000000)
    LLM_GLOBAL_DAILY_TOKEN_BUDGET: int = Field(default=250000, ge=1000, le=50000000)
    LLM_ENABLE_STRUCTURED_CLASSIFIER: bool = False
    LLM_VERIFY_MODEL_AVAILABILITY: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
