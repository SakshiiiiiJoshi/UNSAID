from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import uuid
from .user import Base


class PrivacyEvent(Base):
    """Non-content privacy audit ledger for Privacy Receipts.

    Never stores message text, memory content, audio, or clinical data.
    """

    __tablename__ = "privacy_events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    event_type = Column(String, nullable=False, index=True)
    item_count = Column(Integer, nullable=False, default=1)
    inference_location = Column(String, nullable=False, default="local_fallback")
    provider_name = Column(String, nullable=True)
    shared_externally = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    owner_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    owner = relationship("User", back_populates="privacy_events")
