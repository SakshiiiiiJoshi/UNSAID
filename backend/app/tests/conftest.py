"""Pytest fixtures for UNSAID backend tests using in-memory async SQLite."""

from collections.abc import AsyncIterator
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.routes.user import auth_rate_limiter
from app.core.config import Settings
from app.db.models.checkin import CheckIn  # noqa: F401
from app.db.models.memory import Memory  # noqa: F401
from app.db.models.privacy_event import PrivacyEvent  # noqa: F401
from app.db.models.user import Base
from app.db.session import get_db
from app.main import app
from app.services.llm_service import usage_tracker


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def reset_usage_tracker():
    """Reset in-memory rate limits and usage counters between tests."""
    usage_tracker._global_tokens_today = 0
    usage_tracker._user_tokens_today.clear()
    usage_tracker._user_timestamps.clear()
    usage_tracker._provider_totals.clear()
    usage_tracker._deterministic_fallbacks = 0
    auth_rate_limiter.clear()
    yield


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        SECRET_KEY="synthetic-test-secret-key-not-for-production",
        LLM_PROVIDER="groq",
        GEMINI_API_KEY="synthetic-gemini-key",
        GROQ_API_KEY="synthetic-groq-key",
        NVIDIA_API_KEY="synthetic-nvidia-key",
        OLLAMA_ENABLED=True,
        LLM_MAX_RETRIES=1,
        LLM_RETRY_BACKOFF_SECONDS=0.0,
        LLM_TIMEOUT_SECONDS=2.0,
    )


@pytest.fixture
async def async_db() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def async_client(async_db: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    async def _override_get_db():
        yield async_db

    app.dependency_overrides[get_db] = _override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
