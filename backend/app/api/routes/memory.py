from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import MemoryNotFound
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.memory import (
    MemoryCreate,
    MemoryDelete,
    MemoryOut,
    MemoryUpdate,
    PrivacyEventOut,
    PrivacyReceipt,
)
from app.services.memory_vault import (
    clear_all_memories,
    create_memory,
    delete_memory,
    get_latest_privacy_receipt,
    get_memories,
    get_memory,
    list_privacy_events,
    purge_expired_memories,
    update_memory,
)

router = APIRouter()


@router.post("", response_model=MemoryOut, status_code=201, include_in_schema=False)
@router.post("/", response_model=MemoryOut, status_code=201)
async def save_memory(
    memory_in: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Store an encrypted memory in the vault respecting explicit retention consent."""
    return await create_memory(db, memory_in, current_user.id)


@router.get("", response_model=List[MemoryOut], include_in_schema=False)
@router.get("/", response_model=List[MemoryOut])
async def list_memories(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return all encrypted memories for the authenticated user."""
    return await get_memories(db, current_user.id, skip, limit)


@router.get("/receipt/latest", response_model=PrivacyReceipt)
async def latest_privacy_receipt(
    window_hours: int = 24,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return a real aggregated Privacy Receipt for the user's recent activity."""
    bounded_hours = max(1, min(window_hours, 24 * 30))
    return await get_latest_privacy_receipt(db, current_user.id, window_hours=bounded_hours)


@router.get("/receipt/log", response_model=List[PrivacyEventOut])
async def privacy_data_log(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return non-content privacy ledger events (zero ciphertext/plaintext)."""
    bounded_limit = max(1, min(limit, 200))
    return await list_privacy_events(db, current_user.id, limit=bounded_limit)


@router.post("/purge-expired")
async def trigger_expired_purge(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run TTL cleanup for expired '7_days' memories."""
    purged = await purge_expired_memories(db)
    return {"purged_count": purged}


@router.delete("", status_code=200, include_in_schema=False)
@router.delete("/", status_code=200)
async def clear_vault(
    crypto_deleted: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete all server-side memories for the authenticated user (crypto-delete pair)."""
    deleted = await clear_all_memories(db, current_user.id, crypto_deleted=crypto_deleted)
    return {"deleted": deleted, "crypto_deleted": crypto_deleted}


@router.get(
    "/{memory_id}",
    response_model=MemoryOut,
    responses={401: {"description": "Authentication required"}, 404: {"description": "Memory not found"}},
)
async def read_memory(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch a single encrypted memory by ID."""
    memory = await get_memory(db, memory_id, current_user.id)
    if not memory:
        raise MemoryNotFound()
    return memory


@router.patch(
    "/{memory_id}",
    response_model=MemoryOut,
    responses={401: {"description": "Authentication required"}, 404: {"description": "Memory not found"}},
)
async def edit_memory(
    memory_id: str,
    memory_in: MemoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update encrypted content, encrypted category, or retention consent for a memory."""
    memory = await update_memory(db, memory_id, memory_in, current_user.id)
    if not memory:
        raise MemoryNotFound()
    return memory


@router.delete(
    "/{memory_id}",
    status_code=204,
    responses={401: {"description": "Authentication required"}, 404: {"description": "Memory not found"}},
)
async def remove_memory(
    memory_id: str,
    crypto_deleted: bool = False,
    confirmation: MemoryDelete | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a memory (server-side) and record a non-content deletion receipt."""
    is_crypto = bool(crypto_deleted or (confirmation and confirmation.crypto_deleted))
    if not await delete_memory(db, memory_id, current_user.id, crypto_deleted=is_crypto):
        raise MemoryNotFound()
