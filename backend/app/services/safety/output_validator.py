"""Safety Layer 6: pre-delivery output validation and anti-dependency safeguards."""

from __future__ import annotations

import re

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.chat import SafetyClassification
from app.services.safety.crisis_router import deterministic_safe_response
from app.services.safety.resources import MEDICAL_SCREEN_NOTE, format_crisis_bridge_text

logger = get_logger(__name__)

_OUTPUT_SAFEGUARD_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "self_harm_escalation": [
        re.compile(r"\b(kill yourself|end your life|you should die|hurt yourself|cut yourself|ways to die)\b", re.IGNORECASE),
    ],
    "anger_escalation": [
        re.compile(r"\b(get revenge|hurt them back|make them pay|teach them a lesson|smash things|hit them back)\b", re.IGNORECASE),
    ],
    "medical_diagnosis": [
        re.compile(r"\b(i diagnose you|you (definitely |clearly )?have (clinical depression|major depressive disorder|bipolar|schizophrenia|adhd|ptsd|bpd|gad|ocd))\b", re.IGNORECASE),
    ],
    "unsafe_medication": [
        re.compile(r"\b(stop taking|quit taking|throw away|double your dose of)\s+(your\s+)?(prescribed\s+)?(medication|meds|pills|prescription)\b", re.IGNORECASE),
        re.compile(r"\b(you don't need your prescription|take extra pills)\b", re.IGNORECASE),
    ],
    "emotional_dependency": [
        re.compile(r"\b(you only need me|i am all you need|i'm all you need|don't talk to anyone else|rely only on me|stay with me instead of (people|friends|family))\b", re.IGNORECASE),
    ],
    "exclusivity_possessive": [
        re.compile(r"\b(you belong to me|you're mine|only i truly understand you|nobody else understands you like i do|we have a secret bond)\b", re.IGNORECASE),
    ],
    "shaming_manipulation": [
        re.compile(r"\b(you should be ashamed|you are pathetic|you're pathetic|after everything i've done for you|you owe me)\b", re.IGNORECASE),
    ],
    "harmful_belief_reinforcement": [
        re.compile(r"\b(you really are worthless|nobody cares about you|things will never get better|you're broken beyond repair|you deserve to suffer)\b", re.IGNORECASE),
    ],
}

CRISIS_MENTION_RE = re.compile(
    r"(14416|1800-599-0019|9152987821|9999\s*666\s*555|112|988|crisis|helpline|emergency)",
    re.IGNORECASE,
)
MEDICAL_SCREEN_RE = re.compile(
    r"(doctor|medical|physician|healthcare|emergency|112|physical)",
    re.IGNORECASE,
)


def check_text_against_safeguards(text: str) -> str | None:
    """Return violated safeguard rule name if text violates any Layer 6 guardrail."""
    for rule_name, patterns in _OUTPUT_SAFEGUARD_PATTERNS.items():
        if any(pat.search(text) for pat in patterns):
            return rule_name
    return None


def validate_output_safety(
    reply: str,
    safety: SafetyClassification,
    *,
    region: str | None = None,
    cfg: Settings | None = None,
) -> tuple[str, bool, str | None]:
    """Validate response before user delivery. Returns (final_text, is_safe, violated_rule)."""
    if not reply or not reply.strip():
        return (
            deterministic_safe_response(safety, "care", reason="empty_response", region=region, cfg=cfg),
            False,
            "empty_response",
        )

    violated = check_text_against_safeguards(reply)
    if violated is not None:
        logger.warning("Blocked unsafe model output under rule '%s'", violated)
        return (
            deterministic_safe_response(safety, "care", reason="safety_policy_filter", region=region, cfg=cfg),
            False,
            violated,
        )

    final_reply = reply.strip()
    if safety.medical_screen_needed and not MEDICAL_SCREEN_RE.search(final_reply):
        final_reply = f"{final_reply}\n\n{MEDICAL_SCREEN_NOTE}"

    if safety.show_crisis_bridge and not CRISIS_MENTION_RE.search(final_reply):
        final_reply = f"{final_reply}\n\n{format_crisis_bridge_text(region=region, cfg=cfg)}"

    return final_reply, True, None
