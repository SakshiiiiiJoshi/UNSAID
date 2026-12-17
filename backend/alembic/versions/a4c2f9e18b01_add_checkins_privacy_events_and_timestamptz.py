"""add_checkins_privacy_events_and_timestamptz

Revision ID: a4c2f9e18b01
Revises: 9107b52d5e53
Create Date: 2026-12-16 16:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a4c2f9e18b01"
down_revision: Union[str, Sequence[str], None] = "9107b52d5e53"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add checkins and privacy_events tables, user tracking opt-out, and TIMESTAMPTZ columns."""
    op.add_column(
        "users",
        sa.Column("checkin_tracking_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.alter_column("users", "created_at", type_=sa.DateTime(timezone=True), existing_nullable=True)
    op.alter_column("memories", "created_at", type_=sa.DateTime(timezone=True), existing_nullable=True)
    op.alter_column("memories", "updated_at", type_=sa.DateTime(timezone=True), existing_nullable=True)

    op.create_table(
        "checkins",
        sa.Column("id", sa.String(), primary_key=True, nullable=False),
        sa.Column("mind", sa.String(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("need", sa.String(), nullable=False),
        sa.Column("safety", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, index=True),
        sa.Column("owner_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    )

    op.create_table(
        "privacy_events",
        sa.Column("id", sa.String(), primary_key=True, nullable=False),
        sa.Column("event_type", sa.String(), nullable=False, index=True),
        sa.Column("item_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("inference_location", sa.String(), nullable=False, server_default="local_fallback"),
        sa.Column("provider_name", sa.String(), nullable=True),
        sa.Column("shared_externally", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, index=True),
        sa.Column("owner_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    )


def downgrade() -> None:
    """Revert checkins, privacy_events, and TIMESTAMPTZ changes."""
    op.drop_table("privacy_events")
    op.drop_table("checkins")
    op.alter_column("memories", "updated_at", type_=sa.DateTime(), existing_nullable=True)
    op.alter_column("memories", "created_at", type_=sa.DateTime(), existing_nullable=True)
    op.alter_column("users", "created_at", type_=sa.DateTime(), existing_nullable=True)
    op.drop_column("users", "checkin_tracking_enabled")
