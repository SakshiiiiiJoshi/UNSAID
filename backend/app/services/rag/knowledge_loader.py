"""Knowledge loader and strict Pydantic validation for the Support Skill Library."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from app.core.logging import get_logger

logger = get_logger(__name__)

KnowledgeCategory = Literal[
    "communication",
    "emotional_regulation",
    "grounding",
    "boundaries",
    "stress_management",
    "connection",
    "decision_support",
    "self_care",
]

ReviewStatus = Literal["draft", "reviewed", "approved", "deprecated"]

_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


class KnowledgeLibraryError(Exception):
    """Raised when a knowledge library fails validation or loading."""


class KnowledgeCard(BaseModel):
    """Validated non-clinical Support Skill card."""

    id: str = Field(..., min_length=3, max_length=100, pattern=r"^[a-z0-9_]+$")
    title: str = Field(..., min_length=3, max_length=160)
    category: KnowledgeCategory
    contexts: list[str] = Field(..., min_length=1, max_length=20)
    keywords: list[str] = Field(..., min_length=1, max_length=30)
    support_strategy: str = Field(..., min_length=3, max_length=120)
    suggested_response_approach: str = Field(..., min_length=10, max_length=1000)
    limitations: str = Field(..., min_length=5, max_length=500)
    contraindications: str = Field(..., min_length=5, max_length=500)
    source_title: str = Field(..., min_length=3, max_length=250)
    source_url: str = Field(..., min_length=8, max_length=500)
    review_status: ReviewStatus
    version: str = Field(..., min_length=5, max_length=32)
    last_reviewed_at: datetime | None = None

    @field_validator(
        "title",
        "support_strategy",
        "suggested_response_approach",
        "limitations",
        "contraindications",
        "source_title",
    )
    @classmethod
    def _reject_blank_strings(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank whitespace")
        return stripped

    @field_validator("contexts", "keywords")
    @classmethod
    def _validate_non_empty_tags(cls, items: list[str]) -> list[str]:
        cleaned = [item.strip() for item in items if isinstance(item, str) and item.strip()]
        if len(cleaned) != len(items):
            raise ValueError("Tags cannot contain empty strings")
        return cleaned

    @field_validator("source_url")
    @classmethod
    def _validate_source_url(cls, value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("source_url must be a valid http/https URL")
        return value.strip()

    @field_validator("version")
    @classmethod
    def _validate_semver(cls, value: str) -> str:
        if not _SEMVER_RE.match(value.strip()):
            raise ValueError("version must follow MAJOR.MINOR.PATCH format")
        return value.strip()

    @model_validator(mode="after")
    def _validate_approval_metadata(self) -> "KnowledgeCard":
        if self.review_status == "approved":
            if self.last_reviewed_at is None:
                raise ValueError("Approved knowledge cards require last_reviewed_at")
            if not self.source_title or not self.source_url:
                raise ValueError("Approved knowledge cards require source metadata")
        return self


def build_searchable_text(card: KnowledgeCard) -> str:
    """Build normalized searchable text preserving strategy and context cues."""
    contexts_text = ", ".join(card.contexts)
    keywords_text = ", ".join(card.keywords)
    return (
        f"Title: {card.title}\n"
        f"Category: {card.category}\n"
        f"Strategy: {card.support_strategy}\n"
        f"Contexts: {contexts_text}\n"
        f"Keywords: {keywords_text}\n"
        f"Approach: {card.suggested_response_approach}"
    )


def _resolve_knowledge_path(path: str | Path) -> Path:
    candidate = Path(path)
    if candidate.is_absolute() or candidate.exists():
        return candidate
    backend_root = Path(__file__).resolve().parents[3]
    return backend_root / candidate


def validate_knowledge_library(
    path: str | Path = "app/knowledge/support_skills.json",
    *,
    allow_drafts: bool = False,
) -> tuple[list[KnowledgeCard], dict]:
    """Strictly validate a knowledge JSON file and filter by review status."""
    resolved = _resolve_knowledge_path(path)
    if not resolved.exists():
        raise KnowledgeLibraryError(f"Knowledge library file not found: {resolved.name}")

    try:
        raw_text = resolved.read_text(encoding="utf-8")
        raw_data = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        raise KnowledgeLibraryError(f"Malformed knowledge library JSON: {type(exc).__name__}") from exc

    if not isinstance(raw_data, list):
        raise KnowledgeLibraryError("Knowledge library root JSON must be a list of cards")

    if not raw_data:
        return [], {"total_raw": 0, "eligible": 0, "excluded_status": 0}

    seen_ids: set[str] = set()
    eligible: list[KnowledgeCard] = []
    excluded_status = 0

    for idx, entry in enumerate(raw_data):
        try:
            card = KnowledgeCard.model_validate(entry)
        except ValidationError as exc:
            raise KnowledgeLibraryError(f"Invalid knowledge card at index {idx}: {exc.errors()[0]['msg']}") from exc

        if card.id in seen_ids:
            raise KnowledgeLibraryError(f"Duplicate knowledge card id '{card.id}'")
        seen_ids.add(card.id)

        if card.review_status == "deprecated":
            excluded_status += 1
            continue
        if card.review_status == "approved":
            eligible.append(card)
        elif allow_drafts and card.review_status in ("draft", "reviewed"):
            eligible.append(card)
        else:
            excluded_status += 1

    return eligible, {
        "total_raw": len(raw_data),
        "eligible": len(eligible),
        "excluded_status": excluded_status,
    }


def load_knowledge(
    path: str | Path = "app/knowledge/support_skills.json",
    *,
    allow_drafts: bool = False,
    fail_on_error: bool = False,
) -> list[KnowledgeCard]:
    """Load validated knowledge cards; fails safely at runtime when fail_on_error=False."""
    try:
        cards, _ = validate_knowledge_library(path, allow_drafts=allow_drafts)
        return cards
    except KnowledgeLibraryError as exc:
        logger.warning("Knowledge library failed validation: %s", exc)
        if fail_on_error:
            raise
        return []
