"""Real PostgreSQL (asyncpg) integration tests.

Separately marked and skipped by default unless RUN_POSTGRES_TESTS=1.
Tests real TIMESTAMPTZ columns, Alembic-migrated tables, memory retention/TTL,
and privacy event logging against the development PostgreSQL DB without resetting it.
"""

from datetime import datetime, timedelta, timezone
import os
import uuid
import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.models.memory import Memory
from app.db.models.privacy_event import PrivacyEvent
from app.db.models.user import User
from app.schemas.memory import MemoryCreate
from app.services.memory_vault import (
    create_memory,
    get_latest_privacy_receipt,
    purge_expired_memories,
)

POSTGRES_TESTS_ENABLED = os.getenv("RUN_POSTGRES_TESTS") == "1"


@pytest.mark.postgres
@pytest.mark.skipif(not POSTGRES_TESTS_ENABLED, reason="Optional PostgreSQL test (set RUN_POSTGRES_TESTS=1)")
@pytest.mark.anyio
async def test_postgres_tables_timestamptz_and_vault_ttl():
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    synthetic_username = f"pg_test_{uuid.uuid4().hex[:12]}"
    created_user_id: str | None = None

    try:
        async with session_factory() as db:
            # Verify all expected tables exist in public schema
            tables = (
                await db.execute(
                    text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                )
            ).scalars().all()
            for expected in ("alembic_version", "users", "memories", "checkins", "privacy_events"):
                assert expected in tables

            user = User(
                username=synthetic_username,
                hashed_password=get_password_hash("synthetic_pg_pass_123"),
                checkin_tracking_enabled=False,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
            created_user_id = user.id

            # Store 7_days and vault memories using Base64 payloads
            m_7d = await create_memory(
                db,
                MemoryCreate(encrypted_data="cGctc3ludGhldGljLTdk", retention="7_days"),
                user.id,
            )
            m_vault = await create_memory(
                db,
                MemoryCreate(encrypted_data="cGctc3ludGhldGljLXZhdWx0", retention="vault"),
                user.id,
            )
            assert m_7d.retention == "7_days"
            assert m_vault.retention == "vault"

            # Backdate both using real PostgreSQL TIMESTAMPTZ
            old_ts = datetime.now(timezone.utc) - timedelta(days=8)
            m_7d.created_at = old_ts
            m_vault.created_at = old_ts
            await db.commit()

            purged = await purge_expired_memories(db)
            assert purged >= 1

            remaining_ids = (
                await db.execute(select(Memory.id).where(Memory.owner_id == user.id))
            ).scalars().all()
            assert remaining_ids == [m_vault.id]

            receipt = await get_latest_privacy_receipt(db, user.id)
            assert receipt.stored_count == 2
            assert receipt.expired_count >= 1
    finally:
        # Clean up ONLY the synthetic test user (cascades its own memories/privacy_events)
        if created_user_id is not None:
            async with session_factory() as cleanup_db:
                await cleanup_db.execute(delete(PrivacyEvent).where(PrivacyEvent.owner_id == created_user_id))
                await cleanup_db.execute(delete(Memory).where(Memory.owner_id == created_user_id))
                await cleanup_db.execute(delete(User).where(User.id == created_user_id))
                await cleanup_db.commit()
        await engine.dispose()
