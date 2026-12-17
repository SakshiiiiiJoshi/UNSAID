from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.chat import (
    BlankModeRequest,
    BlankModeResponse,
    ChatRequest,
    ChatResponse,
    CheckInRequest,
    CheckInResponse,
    HelpNowResponse,
    RehearsalResponse,
    RehearsalSetup,
    WeeklyPatternsResponse,
)
from app.services.blank_mode import get_blank_mode_starter, handle_blank_mode
from app.services.checkin_service import (
    build_weekly_patterns,
    clear_all_checkins,
    create_checkin,
    delete_checkin,
    list_checkins,
)
from app.services.llm_service import (
    generate_chat_response,
    generate_rehearsal_response,
    stream_chat_response,
)
from app.services.memory_vault import record_privacy_event
from app.services.safety import build_help_now_response

router = APIRouter()


@router.post("", response_model=ChatResponse, include_in_schema=False)
@router.post("/", response_model=ChatResponse)
async def chat_interaction(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Main companion chat endpoint with ECE, 6-layer safety, and privacy receipt."""
    response = await generate_chat_response(request, user_id=current_user.id)
    shared_count = (
        len(request.selected_memories)
        if (request.memory_consent_acknowledged and request.selected_memories)
        else 0
    )
    shared_external = bool(shared_count > 0 and response.inference_location == "cloud")
    await record_privacy_event(
        db,
        owner_id=current_user.id,
        event_type="chat_inference" if request.remember_session else "chat_ephemeral",
        item_count=1,
        inference_location=response.inference_location,
        provider_name=response.provider_used,
        shared_externally=shared_external,
    )
    if shared_count > 0:
        await record_privacy_event(
            db,
            owner_id=current_user.id,
            event_type="chat_memory_shared",
            item_count=shared_count,
            inference_location=response.inference_location,
            provider_name=response.provider_used,
            shared_externally=shared_external,
        )
    return response


@router.post("/session/discard")
async def discard_ephemeral_session(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record an explicit user-triggered ephemeral session discard (zero conversation text stored)."""
    await record_privacy_event(
        db,
        owner_id=current_user.id,
        event_type="session_discarded",
        item_count=1,
        inference_location="local_fallback",
        shared_externally=False,
    )
    return {"discarded": True, "timestamp": datetime.now(timezone.utc).isoformat()}


@router.post(
    "/stream",
    responses={
        200: {
            "description": "Server-Sent Events text stream ending with `data: [DONE]`",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        },
        401: {"description": "Authentication required"},
    },
)
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """Streaming companion chat — returns Server-Sent Events with incremental safety validation."""
    async def event_generator():
        async for chunk in stream_chat_response(request, user_id=current_user.id):
            for line in chunk.splitlines() or [""]:
                yield f"data: {line}\n"
            yield "\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/checkin", response_model=CheckInResponse)
async def emotional_checkin(
    checkin: CheckInRequest,
    region: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """10-20 second emotional check-in persisted when user tracking consent is active."""
    return await create_checkin(db, checkin, current_user, region=region)


@router.get("/checkin", response_model=List[CheckInResponse])
async def get_checkin_history(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return user's stored emotional check-ins (newest first)."""
    return await list_checkins(db, current_user.id, skip=skip, limit=limit)


@router.get("/checkin/patterns", response_model=WeeklyPatternsResponse)
async def get_weekly_patterns(
    days: int = 7,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return non-diagnostic, evidence-linked weekly check-in patterns."""
    bounded_days = max(1, min(days, 90))
    return await build_weekly_patterns(db, current_user, days=bounded_days)


@router.delete(
    "/checkin/{checkin_id}",
    status_code=204,
    responses={401: {"description": "Authentication required"}, 404: {"description": "Check-in not found"}},
)
async def remove_checkin(
    checkin_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a single emotional check-in."""
    if not await delete_checkin(db, checkin_id, current_user.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Check-in not found")


@router.delete("/checkin", status_code=200)
async def clear_checkins(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete all emotional check-in history for the authenticated user."""
    deleted = await clear_all_checkins(db, current_user.id)
    return {"deleted": deleted}


@router.get("/blank", response_model=BlankModeResponse)
async def blank_mode_starter(
    region: str | None = None,
    current_user: User = Depends(get_current_user),
):
    """Return immediate low-cognitive-load Blank Mode prompt deck (no LLM required)."""
    return get_blank_mode_starter(region=region)


@router.post("/blank", response_model=BlankModeResponse)
async def blank_mode_action(
    request: BlankModeRequest,
    current_user: User = Depends(get_current_user),
):
    """Process Blank Mode expression tools (say_it_for_me, give_options, body_first, stay_with_me)."""
    return await handle_blank_mode(request)


@router.get("/help-now", response_model=HelpNowResponse)
async def help_now(region: str | None = None):
    """Independent Help Now crisis & grounding surface (no LLM, no auth barrier)."""
    return build_help_now_response(region=region)


@router.post("/rehearsal", response_model=RehearsalResponse)
async def conversation_rehearsal(
    setup: RehearsalSetup,
    current_user: User = Depends(get_current_user),
):
    """Conversation Gym — multi-turn rehearsal, coach pause, and dynamic control framing."""
    return await generate_rehearsal_response(setup, user_id=current_user.id)
