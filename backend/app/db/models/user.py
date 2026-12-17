from sqlalchemy import Column, String, DateTime, Boolean
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime, timezone
import uuid

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String, unique=True, index=True, nullable=True)
    hashed_password = Column(String, nullable=True)
    public_key = Column(String, nullable=True)
    checkin_tracking_enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    is_active = Column(Boolean, default=True)

    memories = relationship("Memory", back_populates="owner", cascade="all, delete-orphan")
    checkins = relationship("CheckIn", back_populates="owner", cascade="all, delete-orphan")
    privacy_events = relationship("PrivacyEvent", back_populates="owner", cascade="all, delete-orphan")
