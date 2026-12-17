"""
Memory Vault Service — CRUD, consent enforcement, 7-day TTL purge, and Privacy Receipts.

The server NEVER decrypts data. It stores and returns ciphertext only.
Encryption/decryption is the client's responsibility using AES-GCM-256 keys
held on the user's device.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.memory import Memory
from app.db.models.privacy_event import PrivacyEvent
from app.schemas.memory import MemoryCreate, MemoryUpdate, PrivacyReceipt


async def record_privacy_event(
    db: AsyncSession,
    *,
    owner_id: str,
    event_type: str,
    item_count: int = 1,
    inference_location: str = "local_fallback",
    provider_name: str | None = None,
    shared_externally: bool = False,
    commit: bool = True,
) -> PrivacyEvent:
    """Append a non-content event to the user's privacy ledger."""
    event = PrivacyEvent(
        owner_id=owner_id,
        event_type=event_type,
        item_count=item_count,
        inference_location=inference_location,
        provider_name=provider_name,
        shared_externally=shared_externally,
    )
    db.add(event)
    if commit:
        await db.commit()
        await db.refresh(event)
    return event


async def create_memory(db: AsyncSession, memory_in: MemoryCreate, owner_id: str) -> Memory:
    """Store a new encrypted memory respecting the user's retention dial."""
    db_memory = Memory(
        encrypted_data=memory_in.encrypted_data,
        encrypted_category=memory_in.encrypted_category,
        retention=memory_in.retention,
        owner_id=owner_id,
    )
    db.add(db_memory)
    db.add(
        PrivacyEvent(
            owner_id=owner_id,
            event_type="memory_stored",
            item_count=1,
            inference_location="local_fallback",
            shared_externally=False,
        )
    )
    await db.commit()
    await db.refresh(db_memory)
    return db_memory


async def get_memories(
    db: AsyncSession, owner_id: str, skip: int = 0, limit: int = 50
) -> list[Memory]:
    """Return all encrypted memories for a user (server returns ciphertext)."""
    result = await db.execute(
        select(Memory)
        .where(Memory.owner_id == owner_id)
        .order_by(Memory.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_memory(db: AsyncSession, memory_id: str, owner_id: str) -> Memory | None:
    """Get a single memory, scoped to the owner."""
    result = await db.execute(
        select(Memory).where(Memory.id == memory_id, Memory.owner_id == owner_id)
    )
    return result.scalar_one_or_none()


async def update_memory(
    db: AsyncSession,
    memory_id: str,
    memory_in: MemoryUpdate,
    owner_id: str,
) -> Memory | None:
    """Edit an existing encrypted memory or update its retention consent."""
    memory = await get_memory(db, memory_id, owner_id)
    if not memory:
        return None
    if memory_in.encrypted_data is not None:
        memory.encrypted_data = memory_in.encrypted_data
    if memory_in.encrypted_category is not None:
        memory.encrypted_category = memory_in.encrypted_category
    if memory_in.retention is not None:
        memory.retention = memory_in.retention
    memory.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(memory)
    return memory


async def delete_memory(
    db: AsyncSession,
    memory_id: str,
    owner_id: str,
    *,
    crypto_deleted: bool = False,
) -> bool:
    """Delete memory from the database and log non-content deletion event."""
    memory = await get_memory(db, memory_id, owner_id)
    if not memory:
        return False
    await db.delete(memory)
    db.add(
        PrivacyEvent(
            owner_id=owner_id,
            event_type="memory_crypto_deleted" if crypto_deleted else "memory_deleted",
            item_count=1,
            inference_location="local_fallback",
            shared_externally=False,
        )
    )
    await db.commit()
    return True


async def clear_all_memories(
    db: AsyncSession,
    owner_id: str,
    *,
    crypto_deleted: bool = False,
) -> int:
    """Delete all server-side encrypted memories for a user (crypto-delete pair)."""
    result = await db.execute(delete(Memory).where(Memory.owner_id == owner_id))
    deleted_count = int(result.rowcount or 0)
    if deleted_count > 0:
        db.add(
            PrivacyEvent(
                owner_id=owner_id,
                event_type="memory_crypto_deleted" if crypto_deleted else "memory_deleted",
                item_count=deleted_count,
                inference_location="local_fallback",
                shared_externally=False,
            )
        )
    await db.commit()
    return deleted_count


async def purge_expired_memories(
    db: AsyncSession,
    *,
    now: datetime | None = None,
) -> int:
    """Delete ONLY memories with retention='7_days' past their 7-day TTL.

    Preserves 'vault' and 'until_delete' memories.
    """
    current_time = now or datetime.now(timezone.utc)
    cutoff = current_time - timedelta(days=7)

    # Identify affected owners/counts before deleting so receipts stay accurate.
    rows = await db.execute(
        select(Memory.owner_id).where(
            Memory.retention == "7_days",
            Memory.created_at < cutoff,
        )
    )
    owner_counts: dict[str, int] = defaultdict(int)
    for (owner_id,) in rows.all():
        owner_counts[owner_id] += 1

    if not owner_counts:
        return 0

    result = await db.execute(
        delete(Memory).where(
            Memory.retention == "7_days",
            Memory.created_at < cutoff,
        )
    )
    for owner_id, count in owner_counts.items():
        db.add(
            PrivacyEvent(
                owner_id=owner_id,
                event_type="memory_auto_expired",
                item_count=count,
                inference_location="local_fallback",
                shared_externally=False,
            )
        )
    await db.commit()
    return int(result.rowcount or 0)


async def list_privacy_events(
    db: AsyncSession,
    owner_id: str,
    *,
    limit: int = 50,
) -> list[PrivacyEvent]:
    result = await db.execute(
        select(PrivacyEvent)
        .where(PrivacyEvent.owner_id == owner_id)
        .order_by(PrivacyEvent.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_latest_privacy_receipt(
    db: AsyncSession,
    owner_id: str,
    *,
    window_hours: int = 24,
) -> PrivacyReceipt:
    """Aggregate real non-content privacy events for the user's Privacy Receipt."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    result = await db.execute(
        select(PrivacyEvent)
        .where(PrivacyEvent.owner_id == owner_id, PrivacyEvent.created_at >= cutoff)
        .order_by(PrivacyEvent.created_at.desc())
    )
    events = list(result.scalars().all())

    stored = 0
    deleted = 0
    crypto_deleted = 0
    expired = 0
    session_discarded = 0
    shared_memories = 0
    shared_externally = False
    latest_location = "local_fallback"
    latest_provider: str | None = None
    found_inference = False
    latest_session_remembered = True

    for ev in events:
        if ev.event_type == "memory_stored":
            stored += ev.item_count
        elif ev.event_type == "memory_deleted":
            deleted += ev.item_count
        elif ev.event_type == "memory_crypto_deleted":
            deleted += ev.item_count
            crypto_deleted += ev.item_count
        elif ev.event_type == "memory_auto_expired":
            expired += ev.item_count
        elif ev.event_type == "session_discarded":
            session_discarded += ev.item_count
        elif ev.event_type == "chat_memory_shared":
            shared_memories += ev.item_count
            if ev.shared_externally:
                shared_externally = True
        elif ev.event_type in ("chat_inference", "chat_ephemeral"):
            if ev.shared_externally:
                shared_externally = True
            if not found_inference:
                found_inference = True
                latest_session_remembered = ev.event_type == "chat_inference"
                if ev.inference_location in ("on_device", "cloud", "local_fallback"):
                    latest_location = ev.inference_location
                latest_provider = ev.provider_name

    return PrivacyReceipt(
        stored_count=stored,
        deleted_count=deleted,
        crypto_deleted_count=crypto_deleted,
        expired_count=expired,
        session_discarded_count=session_discarded,
        shared_memory_count=shared_memories,
        inference_location=latest_location,  # type: ignore[arg-type]
        provider_name=latest_provider,
        encryption_key_holder="this_device",
        shared_externally=shared_externally,
        session_remembered=latest_session_remembered,
        generated_at=datetime.now(timezone.utc),
    )


def build_privacy_receipt(
    stored: int = 0,
    deleted: int = 0,
    *,
    crypto_deleted: int = 0,
    expired: int = 0,
    session_discarded: int = 0,
    shared_memory_count: int = 0,
    shared_externally: bool = False,
    inference_location: str = "cloud",
    provider_name: str | None = None,
    session_remembered: bool = True,
) -> PrivacyReceipt:
    """Build a Privacy Receipt summary for a chat or session response."""
    loc = inference_location if inference_location in ("on_device", "cloud", "local_fallback") else "local_fallback"
    return PrivacyReceipt(
        stored_count=stored,
        deleted_count=deleted,
        crypto_deleted_count=crypto_deleted,
        expired_count=expired,
        session_discarded_count=session_discarded,
        shared_memory_count=shared_memory_count,
        inference_location=loc,  # type: ignore[arg-type]
        provider_name=provider_name,
        encryption_key_holder="this_device",
        shared_externally=shared_externally,
        session_remembered=session_remembered,
        generated_at=datetime.now(timezone.utc),
    )
