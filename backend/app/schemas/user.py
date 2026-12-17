from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


# --- Registration & Auth ---

class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    checkin_tracking_enabled: bool = True
    created_at: datetime
    is_active: bool


# --- Preferences ---

class UserPreferencesUpdate(BaseModel):
    """User-controlled settings like companion mode, tone intensity, and tracking consent."""
    preferred_mode: Optional[str] = Field(
        None,
        description="Companion mode: soft, straight, coach, fire, sarcastic_light, quiet, rehearsal, care, empathy, rage, angry, sarcastic, calm, auto"
    )
    tone_intensity: Optional[int] = Field(
        None, ge=1, le=5,
        description="1 = very gentle, 5 = very direct"
    )
    checkin_tracking_enabled: Optional[bool] = Field(
        None,
        description="Allow persisting emotional check-ins (False disables check-in storage)"
    )
