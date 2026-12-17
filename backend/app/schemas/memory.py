from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
import base64
import binascii

RetentionSetting = Literal["7_days", "until_delete", "vault"]


class MemoryCreate(BaseModel):
    """Memory creation payload.

    Note: The server validates Base64 format only (format/transport check, NOT encryption).
    Client-side AES-GCM-256 encryption is required in Phase 5 before real-user deployment.
    """
    encrypted_data: str = Field(..., min_length=1, max_length=32768, description="Base64-encoded payload (client AES-GCM ciphertext expected)")
    encrypted_category: Optional[str] = Field(None, max_length=2048, description="Optional Base64/opaque category tag")
    retention: RetentionSetting = Field(
        ..., description="Memory dial setting chosen by user"
    )

    @field_validator("encrypted_data")
    @classmethod
    def _validate_base64_format(cls, value: str) -> str:
        """Verify valid Base64 syntax only; this does NOT verify encryption."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("encrypted_data cannot be blank")
        try:
            base64.b64decode(stripped, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("encrypted_data must be valid Base64-encoded data")
        return stripped


class MemoryUpdate(BaseModel):
    """Explicit user approval/edit of a vault memory."""
    encrypted_data: Optional[str] = Field(None, min_length=1, max_length=32768)
    encrypted_category: Optional[str] = Field(None, max_length=2048)
    retention: Optional[RetentionSetting] = None

    @field_validator("encrypted_data")
    @classmethod
    def _validate_optional_base64(cls, value: Optional[str]) -> Optional[str]:
        """Verify valid Base64 syntax only; this does NOT verify encryption."""
        if value is None:
            return None
        stripped = value.strip()
        try:
            base64.b64decode(stripped, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("encrypted_data must be valid Base64-encoded data")
        return stripped


class MemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    encrypted_data: str
    encrypted_category: Optional[str]
    retention: str
    created_at: datetime
    updated_at: datetime


class MemoryDelete(BaseModel):
    """For crypto-delete: client confirms key destruction on their side."""
    memory_id: str
    crypto_deleted: bool = Field(
        ..., description="Client confirms the local AES key for this item was destroyed"
    )


class PrivacyEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    item_count: int
    inference_location: str
    provider_name: Optional[str] = None
    shared_externally: bool = False
    created_at: datetime


class PrivacyReceipt(BaseModel):
    """Returned after a sensitive session summarising all data actions."""
    stored_count: int = Field(0, description="Items saved to vault (user-approved)")
    deleted_count: int = Field(0, description="Messages/items user cleared")
    crypto_deleted_count: int = Field(0, description="Items deleted with client key destruction")
    expired_count: int = Field(0, description="7-day items automatically purged")
    session_discarded_count: int = Field(0, description="Explicitly discarded ephemeral sessions")
    shared_memory_count: int = Field(0, description="User-selected Vault items shared with AI")
    inference_location: Literal["on_device", "cloud", "local_fallback"] = "cloud"
    provider_name: Optional[str] = None
    encryption_key_holder: str = "this_device"
    shared_externally: bool = False
    session_remembered: bool = True
    generated_at: Optional[datetime] = None
