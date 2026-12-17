"""Check-in persistence and non-diagnostic weekly pattern summaries."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings as default_settings
from app.db.models.checkin import CheckIn
from app.db.models.privacy_event import PrivacyEvent
from app.db.models.user import User
from app.schemas.chat import (
    CheckInRequest,
    CheckInResponse,
    WeeklyPatternCard,
    WeeklyPatternsResponse,
)
from app.services.safety import build_help_now_response


async def create_checkin(
    db: AsyncSession,
    checkin_in: CheckInRequest,
    owner: User,
    *,
    region: str | None = None,
    cfg: Settings | None = None,
) -> CheckInResponse:
    """Handle an emotional check-in; never diagnose.

    Plaintext check-in storage remains disabled unless BOTH
    ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=True and user checkin_tracking_enabled=True.
    """
    active_cfg = cfg or default_settings
    help_now = build_help_now_response(region=region, cfg=active_cfg) if checkin_in.safety == "unsafe" else None

    if (
        not active_cfg.ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE
        or not owner.checkin_tracking_enabled
        or not checkin_in.allow_persistence
    ):
        return CheckInResponse(
            id=str(uuid.uuid4()),
            mind=checkin_in.mind,
            body=checkin_in.body,
            need=checkin_in.need,
            safety=checkin_in.safety,
            note=None,
            persisted=False,
            help_now=help_now,
            created_at=datetime.now(timezone.utc),
        )

    db_checkin = CheckIn(
        mind=checkin_in.mind,
        body=checkin_in.body,
        need=checkin_in.need,
        safety=checkin_in.safety,
        note=checkin_in.note,
        owner_id=owner.id,
    )
    db.add(db_checkin)
    db.add(
        PrivacyEvent(
            owner_id=owner.id,
            event_type="checkin_stored",
            item_count=1,
            inference_location="local_fallback",
            shared_externally=False,
        )
    )
    await db.commit()
    await db.refresh(db_checkin)
    return CheckInResponse(
        id=db_checkin.id,
        mind=db_checkin.mind,
        body=db_checkin.body,
        need=db_checkin.need,
        safety=db_checkin.safety,
        note=db_checkin.note,
        persisted=True,
        help_now=help_now,
        created_at=db_checkin.created_at,
    )


async def list_checkins(
    db: AsyncSession,
    owner_id: str,
    *,
    skip: int = 0,
    limit: int = 50,
) -> list[CheckIn]:
    result = await db.execute(
        select(CheckIn)
        .where(CheckIn.owner_id == owner_id)
        .order_by(CheckIn.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


async def delete_checkin(db: AsyncSession, checkin_id: str, owner_id: str) -> bool:
    result = await db.execute(
        select(CheckIn).where(CheckIn.id == checkin_id, CheckIn.owner_id == owner_id)
    )
    checkin = result.scalar_one_or_none()
    if checkin is None:
        return False
    await db.delete(checkin)
    db.add(
        PrivacyEvent(
            owner_id=owner_id,
            event_type="checkin_deleted",
            item_count=1,
            inference_location="local_fallback",
            shared_externally=False,
        )
    )
    await db.commit()
    return True


async def clear_all_checkins(db: AsyncSession, owner_id: str) -> int:
    result = await db.execute(delete(CheckIn).where(CheckIn.owner_id == owner_id))
    deleted_count = int(result.rowcount or 0)
    if deleted_count > 0:
        db.add(
            PrivacyEvent(
                owner_id=owner_id,
                event_type="checkin_deleted",
                item_count=deleted_count,
                inference_location="local_fallback",
                shared_externally=False,
            )
        )
    await db.commit()
    return deleted_count


async def build_weekly_patterns(
    db: AsyncSession,
    owner: User,
    *,
    days: int = 7,
) -> WeeklyPatternsResponse:
    """Build plain-language, evidence-linked weekly observations (no clinical labels)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(CheckIn)
        .where(CheckIn.owner_id == owner.id, CheckIn.created_at >= cutoff)
        .order_by(CheckIn.created_at.desc())
    )
    rows = list(result.scalars().all())
    if not rows:
        return WeeklyPatternsResponse(
            days=days,
            total_checkins=0,
            tracking_enabled=owner.checkin_tracking_enabled,
            patterns=[],
        )

    mind_ids: dict[str, list[str]] = defaultdict(list)
    body_ids: dict[str, list[str]] = defaultdict(list)
    need_ids: dict[str, list[str]] = defaultdict(list)
    unsure_ids: list[str] = []

    for row in rows:
        mind_ids[row.mind].append(row.id)
        body_ids[row.body].append(row.id)
        need_ids[row.need].append(row.id)
        if row.safety in ("unsure", "unsafe"):
            unsure_ids.append(row.id)

    top_mind, top_mind_ids = max(mind_ids.items(), key=lambda kv: len(kv[1]))
    top_body, top_body_ids = max(body_ids.items(), key=lambda kv: len(kv[1]))
    top_need, top_need_ids = max(need_ids.items(), key=lambda kv: len(kv[1]))

    patterns = [
        WeeklyPatternCard(
            title="Recurring mind state",
            observation=f"You noticed feeling '{top_mind}' in {len(top_mind_ids)} of your last {len(rows)} check-ins.",
            count=len(top_mind_ids),
            evidence_checkin_ids=top_mind_ids,
        ),
        WeeklyPatternCard(
            title="Body signal pattern",
            observation=f"Your body checked in as '{top_body}' {len(top_body_ids)} time(s) this week.",
            count=len(top_body_ids),
            evidence_checkin_ids=top_body_ids,
        ),
        WeeklyPatternCard(
            title="What you needed most",
            observation=f"You asked for '{top_need}' most often ({len(top_need_ids)} time(s)).",
            count=len(top_need_ids),
            evidence_checkin_ids=top_need_ids,
        ),
    ]
    if unsure_ids:
        patterns.append(
            WeeklyPatternCard(
                title="Safety check-ins needing care",
                observation=f"You marked feeling unsure or unsafe {len(unsure_ids)} time(s); Help Now support is always available.",
                count=len(unsure_ids),
                evidence_checkin_ids=unsure_ids,
            )
        )

    return WeeklyPatternsResponse(
        days=days,
        total_checkins=len(rows),
        tracking_enabled=owner.checkin_tracking_enabled,
        patterns=patterns,
    )
