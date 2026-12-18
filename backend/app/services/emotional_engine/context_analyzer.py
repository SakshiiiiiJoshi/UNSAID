"""Contextual ambiguity, negation, and uncertainty estimation."""

from __future__ import annotations

from dataclasses import dataclass
import re

from app.schemas.chat import ChatMessage, ChatRequest
from app.services.emotional_engine.emotion_classifier import normalize_informal_text

_SARCASM_OR_HUMOR_CUES = ("lol", "lmao", "haha", "hehe", "totally fine", "just great", "oh great", "waah")
_CONTINUATION_CUES = ("yes", "yess", "yeah", "yep", "thats why", "that's why", "haan", "exactly", "same")


@dataclass(frozen=True)
class ContextAnalysisResult:
    uncertainty: float
    is_uncertain: bool
    uncertainty_reason: str | None


def analyze_context_uncertainty(
    request: ChatRequest,
    possible_signals: list[str],
    history: list[ChatMessage] | None = None,
) -> ContextAnalysisResult:
    """Estimate classification uncertainty while accounting for active session continuity."""
    active_history = history if history is not None else request.conversation_history
    lower = normalize_informal_text(request.message)
    words = re.findall(r"[\w\u0900-\u097f']+", lower)
    has_distress_signals = any(s not in ("unclear_or_neutral", "positive_pride") for s in possible_signals)
    has_history_anchor = bool(active_history) and any(c in lower for c in _CONTINUATION_CUES)

    uncertainty = 0.2
    reasons: list[str] = []

    if len(words) <= 3 and not request.explicit_support_need and not has_history_anchor:
        uncertainty += 0.45
        reasons.append("very_short_input")
    if possible_signals == ["unclear_or_neutral"] and not has_history_anchor:
        uncertainty += 0.25
        reasons.append("no_explicit_emotion_cues")
    if len([s for s in possible_signals if s not in ("unclear_or_neutral", "positive_pride")]) >= 3:
        uncertainty += 0.15
        reasons.append("mixed_emotional_signals")
    has_sarcasm_cue = any(cue in lower for cue in _SARCASM_OR_HUMOR_CUES)
    if has_sarcasm_cue and (
        has_distress_signals
        or request.mode in ("sarcastic", "sarcastic_light")
        or "killing me" in lower
        or "jaan le li" in lower
    ):
        uncertainty += 0.35
        reasons.append("humor_or_sarcasm_mixed_with_distress")
    if re.search(r"\b(not|never|don't|nahi|mat|नाही)\b", lower) and has_distress_signals and not has_history_anchor:
        uncertainty += 0.15
        reasons.append("negation_present")

    score = round(min(1.0, uncertainty), 2)
    return ContextAnalysisResult(
        uncertainty=score,
        is_uncertain=score >= 0.50,
        uncertainty_reason=", ".join(reasons) if reasons else None,
    )
