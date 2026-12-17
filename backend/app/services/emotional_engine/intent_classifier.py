"""Conversational intent, support need, and explicit preference extraction."""

from __future__ import annotations

from dataclasses import dataclass
import re

from app.schemas.chat import ChatRequest, ConversationalIntent, SupportNeed

_NEED_CUES: dict[SupportNeed, tuple[str, ...]] = {
    "grounding": (
        "calm me", "calm down", "ground", "breathe", "breathing", "panic", "shaking",
        "shant", "shaant", "saans", "ghabrahat",
        "शांत", "सांस", "घबराहट", "श्वास", "घाबरलो",
    ),
    "listening": (
        "just listen", "no advice", "don't fix", "hear me", "vent", "stay with me",
        "sirf suno", "mat samjhao", "advice mat", "bas sun",
        "सिर्फ सुनो", "सलाह मत", "फक्त ऐक", "काही बोलू नकोस",
    ),
    "rehearsal": (
        "rehearse", "practice saying", "practice talking", "roleplay", "confront", "tell my",
        "baat kaise karu", "bolna hai", "practice",
        "कैसे बोलूं", "कसं सांगू", "सराव",
    ),
    "practical_guidance": (
        "what should i do", "help me plan", "steps", "how do i handle", "advice", "stuck", "next step",
        "kya karu", "kya karoon", "kaise karu", "batao kya",
        "क्या करूं", "कैसे करूं", "काय करू", "कसं सांभाळू", "उपाय",
    ),
    "reflection": (
        "understand", "unpack", "why do i feel", "reflect", "make sense", "confused",
        "samajh nahi", "kyu lag", "kya ho raha",
        "समझ नहीं", "क्यों लग", "काय होतंय", "समजत नाही",
    ),
}


@dataclass(frozen=True)
class IntentResult:
    conversational_intent: ConversationalIntent
    support_need: SupportNeed
    explicit_preferences: dict


def classify_intent_and_preferences(
    request: ChatRequest,
    possible_signals: list[str],
) -> IntentResult:
    """Determine conversational intent and honor explicit user preferences first."""
    text = request.message.strip()
    lower = text.lower()
    words = re.findall(r"[\w\u0900-\u097f']+", lower)

    wants_presence_only = any(
        cue in lower
        for cue in ("just sit with me", "stay with me", "no words", "bas saath raho", "फक्त सोबत राहा")
    )
    wants_no_advice = any(
        cue in lower
        for cue in ("no advice", "just listen", "don't fix", "sirf suno", "advice mat", "फक्त ऐक")
    )

    explicit_preferences = {
        "requested_mode": request.mode,
        "tone_intensity": request.tone_intensity,
        "remember_session": request.remember_session,
        "explicit_support_need": request.explicit_support_need,
        "wants_no_advice": wants_no_advice,
        "wants_presence_only": wants_presence_only,
    }

    inferred_need: SupportNeed | None = request.explicit_support_need
    if inferred_need is None:
        if wants_no_advice or wants_presence_only:
            inferred_need = "listening"
        else:
            for need, cues in _NEED_CUES.items():
                if any(cue in lower for cue in cues):
                    inferred_need = need
                    break

    if inferred_need is None:
        if request.mode in ("quiet", "calm", "care", "soft"):
            inferred_need = "grounding" if "anxiety_panic" in possible_signals else "listening"
        elif request.mode in ("coach", "straight", "rage", "angry"):
            inferred_need = "practical_guidance"
        elif request.mode == "rehearsal":
            inferred_need = "rehearsal"
        else:
            inferred_need = "reflection"

    intent_map: dict[SupportNeed, ConversationalIntent] = {
        "listening": "presence_only" if wants_presence_only else "venting",
        "reflection": "reflection",
        "grounding": "grounding",
        "practical_guidance": "practical_guidance",
        "rehearsal": "rehearsal",
    }
    intent: ConversationalIntent = intent_map[inferred_need]
    has_only_neutral = possible_signals == ["unclear_or_neutral"]
    if len(words) <= 2 and has_only_neutral and not request.explicit_support_need:
        intent = "unclear"

    return IntentResult(
        conversational_intent=intent,
        support_need=inferred_need,
        explicit_preferences=explicit_preferences,
    )
