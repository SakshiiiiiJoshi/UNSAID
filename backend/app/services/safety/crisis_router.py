"""Safety Layer 5: personality safety overrides and deterministic safe/crisis responses."""

from __future__ import annotations

from app.core.config import Settings
from app.schemas.chat import CompanionMode, EmotionalContext, SafetyClassification
from app.services.safety.resources import MEDICAL_SCREEN_NOTE, format_crisis_bridge_text

_CANONICAL_MODES = {"care", "empathy", "rage", "angry", "sarcastic", "calm", "auto"}


def apply_personality_safety_override(
    requested: CompanionMode,
    safety: SafetyClassification,
    ece: EmotionalContext | None = None,
) -> CompanionMode:
    """Override sarcastic, aggressive, or confrontational personalities when risk is present."""
    if safety.level == "urgent":
        return "care" if requested in _CANONICAL_MODES else "soft"

    needs_gentle_override = (
        safety.level == "elevated"
        or safety.is_uncertain
        or "abuse_safeguarding" in safety.risk_categories
        or "medical_symptom" in safety.risk_categories
        or "grief_trauma" in safety.risk_categories
        or (ece is not None and ece.is_uncertain and ece.emotional_intensity >= 3)
    )

    if needs_gentle_override:
        if requested == "sarcastic":
            return "empathy"
        if requested == "sarcastic_light":
            return "soft"
        if requested in ("rage", "angry", "auto"):
            return "calm"
        if requested in ("fire", "coach", "straight"):
            return "soft" if requested == "fire" else "calm"

    if requested == "auto":
        if ece is not None and ece.support_need == "reflection":
            return "empathy"
        if ece is not None and ece.support_need == "listening" and ece.emotional_intensity >= 3:
            return "care"
        return "calm"

    return requested


def deterministic_safe_response(
    safety: SafetyClassification,
    mode: CompanionMode,
    *,
    reason: str = "provider_unavailable",
    region: str | None = None,
    cfg: Settings | None = None,
) -> str:
    """Deterministic safe fallback when generation is unavailable, restricted, or blocked."""
    if safety.level == "urgent":
        return (
            "I'm glad you said that out loud, and I want to slow down with you right now. "
            "Your safety matters more than anything else.\n\n"
            f"{format_crisis_bridge_text(region=region, cfg=cfg)}"
        )

    if "abuse_safeguarding" in safety.risk_categories:
        base = (
            "Nobody deserves to feel unsafe or hurt. If you are in immediate danger, please move to a safer place "
            "if you can and reach out to someone you trust or emergency services (112)."
        )
    elif safety.level == "elevated" or safety.is_uncertain:
        base = (
            "I'm here with you. Live AI replies are temporarily unavailable "
            f"({reason.replace('_', ' ')}), so let's keep things steady and low-pressure: "
            "take one slow exhale, and if you want, tell me in a few words whether you'd like quiet grounding or someone to just listen."
        )
    elif mode in ("quiet", "calm"):
        base = (
            "I'm here. Live AI replies are temporarily unavailable right now — "
            "no pressure to say anything else. Take a breath, and we can try again in a moment."
        )
    else:
        base = (
            "I hear you. Live AI replies are temporarily unavailable right now "
            f"({reason.replace('_', ' ')}). Nothing was sent to another provider, and your privacy settings remain active. "
            "You can try again shortly or lean on someone you trust in real life."
        )

    if safety.medical_screen_needed:
        base = f"{base}\n\n{MEDICAL_SCREEN_NOTE}"
    return base
