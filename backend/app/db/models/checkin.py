from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import uuid
from .user import Base


class CheckIn(Base):
    """Non-diagnostic emotional state check-in (measures state, not identity)."""

    __tablename__ = "checkins"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    mind = Column(String, nullable=False)
    body = Column(String, nullable=False)
    need = Column(String, nullable=False)
    safety = Column(String, nullable=False)
    note = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    owner_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    owner = relationship("User", back_populates="checkins")
