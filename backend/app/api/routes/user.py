from collections import defaultdict, deque
import hashlib
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import SESSION_COOKIE_NAME, get_current_user
from app.core.config import settings
from app.core.exceptions import InvalidCredentials
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.user import Token, UserCreate, UserLogin, UserOut, UserPreferencesUpdate

router = APIRouter()


class AuthRateLimiter:
    """In-memory per-client sliding-window limiter for auth endpoints (no raw IP stored)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def clear(self) -> None:
        self._hits.clear()

    def check_or_raise(self, request: Request, *, limit_per_minute: int | None = None) -> None:
        limit = limit_per_minute or settings.AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE
        forwarded = request.headers.get("x-forwarded-for", "")
        raw_client = forwarded.split(",")[0].strip() if forwarded else (
            request.client.host if request.client else "unknown"
        )
        client_hash = hashlib.sha256(raw_client.encode("utf-8")).hexdigest()[:16]

        now = time.monotonic()
        window = self._hits[client_hash]
        while window and now - window[0] > 60.0:
            window.popleft()
        if len(window) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many authentication attempts. Please wait a minute and try again.",
            )
        window.append(now)


auth_rate_limiter = AuthRateLimiter()


@router.post(
    "/register",
    response_model=UserOut,
    status_code=201,
    responses={409: {"description": "Username already registered"}, 429: {"description": "Rate limit exceeded"}},
)
async def register(
    user_in: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Create a new user account."""
    auth_rate_limiter.check_or_raise(request)
    result = await db.execute(select(User).where(User.username == user_in.username))
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already registered",
        )

    db_user = User(
        username=user_in.username,
        hashed_password=get_password_hash(user_in.password),
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return db_user


@router.post(
    "/login",
    response_model=Token,
    responses={
        401: {"description": "Invalid credentials or inactive account"},
        429: {"description": "Rate limit exceeded"},
    },
)
async def login(
    credentials: UserLogin,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate, return a JWT, and set a persistent HttpOnly session cookie."""
    auth_rate_limiter.check_or_raise(request)
    result = await db.execute(select(User).where(User.username == credentials.username))
    user = result.scalar_one_or_none()
    if not user or not user.is_active or not verify_password(credentials.password, user.hashed_password):
        raise InvalidCredentials()

    token = create_access_token(subject=user.id)
    is_https = (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    return Token(access_token=token)


@router.post("/logout", status_code=200)
async def logout(request: Request, response: Response):
    """Explicitly end the persistent browser session cookie."""
    is_https = (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        samesite="lax",
        secure=is_https,
        httponly=True,
    )
    return {"logged_out": True}


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user."""
    return current_user


@router.patch("/me/preferences", response_model=UserOut)
async def update_preferences(
    prefs: UserPreferencesUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update user consent/tracking preferences."""
    if prefs.checkin_tracking_enabled is not None:
        current_user.checkin_tracking_enabled = prefs.checkin_tracking_enabled
    await db.commit()
    await db.refresh(current_user)
    return current_user
