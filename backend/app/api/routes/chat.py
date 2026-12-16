from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
import uuid
from datetime import datetime, timezone

from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    CheckInRequest,
    CheckInResponse,
    RehearsalSetup,
    RehearsalResponse,
)
from app.db.models.user import User
from app.api.dependencies import get_current_user
from app.services.llm_service import (
    generate_chat_response,
    generate_rehearsal_response,
    stream_chat_response,
)

router = APIRouter()


@router.post("/", response_model=ChatResponse)
async def chat_interaction(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Main companion chat endpoint.
    Pipeline: Safety Router -> Mode Selector -> Provider -> Safety Validation -> Reply
    """
    return await generate_chat_response(request, user_id=current_user.id)


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Streaming companion chat — returns Server-Sent Events with incremental safety validation.
    """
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
    current_user: User = Depends(get_current_user),
):
    """
    10-20 second emotional check-in.
    Measures current state — never produces diagnostic labels.

    TODO: persist check-in to DB for weekly pattern tracking.
    """
    return CheckInResponse(
        id=str(uuid.uuid4()),
        mind=checkin.mind,
        body=checkin.body,
        need=checkin.need,
        safety=checkin.safety,
        created_at=datetime.now(timezone.utc),
    )


@router.post("/rehearsal", response_model=RehearsalResponse)
async def conversation_rehearsal(
    setup: RehearsalSetup,
    current_user: User = Depends(get_current_user),
):
    """
    Conversation Gym — rehearse a difficult conversation through the safety-validated
    provider pipeline.
    """
    return await generate_rehearsal_response(setup, user_id=current_user.id)
