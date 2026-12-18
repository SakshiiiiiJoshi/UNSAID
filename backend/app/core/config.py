from pathlib import Path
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
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=43200, ge=5, le=129600)
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "https://unsaid-quiet.vercel.app",
    ]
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
    OLLAMA_MODEL: str = "gemma3:4b"
    OLLAMA_CLASSIFIER_MODEL: str = "gemma3:4b"
    OLLAMA_NUM_CTX: int = Field(default=4096, ge=512, le=32768)
    OLLAMA_MAX_OUTPUT_TOKENS: int = Field(default=320, ge=64, le=4096)
    OLLAMA_TIMEOUT_SECONDS: float = Field(default=90.0, gt=0.0, le=600.0)
    OLLAMA_TOP_P: float = Field(default=0.9, gt=0.0, le=1.0)
    OLLAMA_TOP_K: int = Field(default=40, ge=1, le=200)
    OLLAMA_REPEAT_PENALTY: float = Field(default=1.18, ge=1.0, le=2.0)
    OLLAMA_REPEAT_LAST_N: int = Field(default=128, ge=0, le=1024)
    OLLAMA_THINK: Optional[bool] = False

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
    LLM_TEMPERATURE: float = Field(default=0.65, ge=0.0, le=1.5)

    AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=30, ge=5, le=1000)
    LLM_RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=20, ge=1, le=600)
    LLM_DAILY_TOKEN_BUDGET_PER_USER: int = Field(default=50000, ge=1000, le=5000000)
    LLM_GLOBAL_DAILY_TOKEN_BUDGET: int = Field(default=250000, ge=1000, le=50000000)
    LLM_ENABLE_STRUCTURED_CLASSIFIER: bool = False
    LLM_VERIFY_MODEL_AVAILABILITY: bool = False

    # ── Memory Vault TTL Scheduler, Privacy Guard & Structured Logging ───────
    ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE: bool = False
    MEMORY_PURGE_INTERVAL_SECONDS: int = Field(default=3600, ge=60, le=86400)
    LOG_JSON_FORMAT: bool = True

    # ── Zero-Budget Local RAG & Embeddings (Phase 4) ─────────────────────────
    ALLOW_PAID_APIS: bool = False
    RAG_ENABLED: bool = True
    RAG_EMBEDDING_MODEL: str = "BAAI/bge-m3"
    RAG_EMBEDDING_REVISION: Optional[str] = "5617a9f61b028005a4858fdac845db406aefb181"
    RAG_EMBEDDING_DEVICE: str = "cpu"
    RAG_EMBEDDING_DIMENSION: int = Field(default=1024, ge=64, le=4096)
    RAG_EMBEDDING_BATCH_SIZE: int = Field(default=4, ge=1, le=64)
    RAG_EMBEDDING_MAX_LENGTH: int = Field(default=512, ge=64, le=8192)
    RAG_TOP_K: int = Field(default=3, ge=1, le=20)
    RAG_MIN_SIMILARITY: float = Field(default=0.5, ge=0.0, le=1.0)
    RAG_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0.0, le=120.0)
    RAG_MAX_CONCURRENT_INFERENCE: int = Field(default=1, ge=1, le=8)
    RAG_MAX_CONTEXT_CHARS: int = Field(default=4000, ge=500, le=20000)
    RAG_LOCAL_FILES_ONLY: bool = True
    RAG_CACHE_ENABLED: bool = True
    RAG_CACHE_DIR: str = ".cache/rag"
    RAG_KNOWLEDGE_PATH: str = "app/knowledge/support_skills.json"

    # ── Regional Crisis Resources (Help Now — LLM-free) ──────────────────────
    CRISIS_REGION: str = "IN"
    CRISIS_RESOURCES: dict[str, list[dict[str, str]]] = {
        "IN": [
            {
                "name": "Tele-MANAS (Govt. of India, 24/7)",
                "contact": "14416 / 1-800-891-4416",
                "availability": "24/7, free, multilingual",
            },
            {
                "name": "Kiran Mental Health Helpline",
                "contact": "1800-599-0019",
                "availability": "24/7, free",
            },
            {
                "name": "iCall (TISS Psychosocial Helpline)",
                "contact": "9152987821",
                "availability": "Mon-Sat, 10 AM - 8 PM",
            },
            {
                "name": "Vandrevala Foundation Helpline",
                "contact": "+91 9999 666 555",
                "availability": "24/7",
            },
            {
                "name": "Emergency Services (India)",
                "contact": "112",
                "availability": "24/7 immediate emergency",
            },
        ],
        "GLOBAL": [
            {
                "name": "US & Canada Suicide & Crisis Lifeline",
                "contact": "988",
                "availability": "24/7, call or text",
            },
            {
                "name": "UK NHS Mental Health / Emergency",
                "contact": "111 (option 2) / 999",
                "availability": "24/7",
            },
            {
                "name": "International Directory (Find A Helpline)",
                "contact": "https://findahelpline.com",
                "availability": "Verified local crisis lines worldwide",
            },
        ],
    }

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        extra="ignore",
    )


settings = Settings()
