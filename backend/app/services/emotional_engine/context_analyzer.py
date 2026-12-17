"""Contextual ambiguity, negation, and uncertainty estimation."""

from __future__ import annotations

from dataclasses import dataclass
import re

from app.schemas.chat import ChatRequest

_SARCASM_OR_HUMOR_CUES = ("lol", "lmao", "haha", "hehe", "totally fine", "just great", "oh great", "waah")


@dataclass(frozen=True)
class ContextAnalysisResult:
    uncertainty: float
    is_uncertain: bool
    uncertainty_reason: str | None


def analyze_context_uncertainty(
    request: ChatRequest,
    possible_signals: list[str],
) -> ContextAnalysisResult:
    """Estimate classification uncertainty from ambiguity, sarcasm cues, or negation."""
    lower = request.message.strip().lower()
    words = re.findall(r"[\w\u0900-\u097f']+", lower)
    has_distress_signals = any(s != "unclear_or_neutral" for s in possible_signals)

    uncertainty = 0.2
    reasons: list[str] = []

    if len(words) <= 3 and not request.explicit_support_need:
        uncertainty += 0.45
        reasons.append("very_short_input")
    if not has_distress_signals:
        uncertainty += 0.25
        reasons.append("no_explicit_emotion_cues")
    if len([s for s in possible_signals if s != "unclear_or_neutral"]) >= 3:
        uncertainty += 0.15
        reasons.append("mixed_emotional_signals")
    if any(cue in lower for cue in _SARCASM_OR_HUMOR_CUES) and has_distress_signals:
        uncertainty += 0.35
        reasons.append("humor_or_sarcasm_mixed_with_distress")
    if re.search(r"\b(not|never|don't|nahi|mat|नाही)\b", lower) and has_distress_signals:
        uncertainty += 0.15
        reasons.append("negation_present")

    score = round(min(1.0, uncertainty), 2)
    return ContextAnalysisResult(
        uncertainty=score,
        is_uncertain=score >= 0.50,
        uncertainty_reason=", ".join(reasons) if reasons else None,
    )
