import asyncio
from contextlib import asynccontextmanager
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import chat, memory, user
from app.core.config import settings
from app.core.logging import configure_logging, get_logger, request_id_var
from app.db.session import AsyncSessionLocal
from app.services.memory_vault import purge_expired_memories

configure_logging(json_format=settings.LOG_JSON_FORMAT)
logger = get_logger(__name__)


async def _memory_ttl_purge_loop(interval_seconds: int) -> None:
    """Periodic background job that deletes expired 7-day memories."""
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            async with AsyncSessionLocal() as session:
                purged = await purge_expired_memories(session)
                if purged:
                    logger.info("Purged %d expired 7-day memories", purged)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Scheduled memory TTL purge failed: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle.

    Schema is managed by Alembic — run `alembic upgrade head` before starting.
    Starts the background 7-day memory expiration loop.
    """
    purge_task = asyncio.create_task(_memory_ttl_purge_loop(settings.MEMORY_PURGE_INTERVAL_SECONDS))
    try:
        yield
    finally:
        purge_task.cancel()
        try:
            await purge_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="UNSAID API — Privacy-first mental health companion",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Attach a per-request correlation ID for structured privacy-safe logging."""
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_var.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_var.reset(token)


# CORS
if settings.BACKEND_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Routes
app.include_router(chat.router, prefix=f"{settings.API_V1_STR}/chat", tags=["chat"])
app.include_router(memory.router, prefix=f"{settings.API_V1_STR}/memory", tags=["memory"])
app.include_router(user.router, prefix=f"{settings.API_V1_STR}/users", tags=["users"])


@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok", "version": settings.VERSION}
