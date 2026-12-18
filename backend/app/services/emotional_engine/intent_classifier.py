"""Conversational intent, support need, and session continuity extraction."""

from __future__ import annotations

from dataclasses import dataclass
import re

from app.schemas.chat import (
    AdvicePreference,
    ChatMessage,
    ChatRequest,
    ConversationalIntent,
    SupportNeed,
)
from app.services.emotional_engine.emotion_classifier import normalize_informal_text

_NEED_CUES: dict[SupportNeed, tuple[str, ...]] = {
    "grounding": (
        "calm me", "calm down", "ground", "breathe", "breathing", "panic", "shaking",
        "shant", "shaant", "saans", "ghabrahat",
        "शांत", "सांस", "घबराहट", "श्वास", "घाबरलो",
    ),
    "listening": (
        "just listen", "no advice", "don't fix", "hear me", "to be heard", "be heard",
        "just wanted to talk", "needed to vent", "just need to vent", "just vent",
        "not looking for advice", "stop giving advice",
        "stay with me", "sirf suno", "sirf sun", "mat samjhao", "advice mat", "bas sun",
        "सिर्फ सुनो", "सलाह मत", "फक्त ऐक", "काही बोलू नकोस",
    ),
    "rehearsal": (
        "rehearse", "practice saying", "practice talking", "roleplay", "confront", "tell my",
        "baat kaise karu", "bolna hai", "practice",
        "कैसे बोलूं", "कसं सांगू", "सराव",
    ),
    "practical_guidance": (
        "what should i do", "help me plan", "give me steps", "how do i handle", "need advice",
        "any advice", "stuck on what to do", "next step", "suggest what",
        "kya karu", "kya karoon", "kaise karu", "batao kya",
        "क्या करूं", "कैसे करूं", "काय करू", "कसं सांभाळू", "उपाय",
    ),
    "reflection": (
        "understand", "unpack", "why do i feel", "reflect", "make sense", "confused",
        "perspective", "another way to see", "another angle", "am i wrong",
        "samajh nahi", "kyu lag", "kya ho raha",
        "समझ नहीं", "क्यों लग", "काय होतंय", "समजत नाही",
    ),
}

_NO_ADVICE_CUES = (
    "no advice", "don't give advice", "dont give advice", "stop giving advice",
    "just listen", "don't fix", "dont fix", "wanted to be heard", "want to be heard",
    "just to be heard", "need to be heard", "just vent", "needed to vent",
    "just need to vent", "sirf suno", "sirf sun",
    "advice mat", "bas sun", "फक्त ऐक", "सलाह मत",
)

_PRESENCE_ONLY_CUES = (
    "just sit with me", "stay with me", "no words", "don't ask", "dont ask",
    "bas saath raho", "फक्त सोबत राहा", "...",
)

_HONEST_CHALLENGE_CUES = (
    "be honest with me", "tell me honestly", "call me out", "am i overreacting",
    "was i wrong", "am i wrong", "don't sugarcoat", "dont sugarcoat", "honest feedback",
    "sach batao", "sach bata", "खरं सांग",
)

_PERSPECTIVE_CUES = (
    "perspective", "other side", "how else can i", "another angle", "blind spot",
    "am i missing", "dusra nazariya", "alag nazariya",
)

_CELEBRATION_CUES = (
    "good news", "got selected", "got the job", "passed my", "i passed", "promoted",
    "i won", "finally finished", "proud of myself", "happy to share", "khush hoon",
    "select ho gaya", "select ho gayi", "खूप छान",
)

_AFFIRMATIVE_CONTINUATIONS = (
    "yes", "yess", "yeah", "yep", "yup", "exactly", "that's why", "thats why",
    "haan", "han", "haanji", "ho", "right", "true", "same",
)


@dataclass(frozen=True)
class IntentResult:
    conversational_intent: ConversationalIntent
    support_need: SupportNeed
    explicit_user_need: str | None
    advice_preference: AdvicePreference
    recent_context_summary: str | None
    questions_already_asked: list[str]
    explicit_preferences: dict


def _extract_questions_asked(history: list[ChatMessage]) -> list[str]:
    """Return questions previously asked by the assistant in active session history."""
    asked: list[str] = []
    for msg in history[-10:]:
        if msg.role != "assistant":
            continue
        for sent in re.split(r"(?<=[?!.])\s+", msg.content.strip()):
            s = sent.strip()
            if s.endswith("?") and len(s) >= 8:
                asked.append(s[:160])
    return asked[-6:]


def _build_session_summary(
    history: list[ChatMessage],
    *,
    sticky_no_advice: bool,
    explicit_need: str | None,
) -> str | None:
    """Summarize prior active-tab user context concisely (non-persisted)."""
    user_turns = [m.content.strip() for m in history[-8:] if m.role == "user" and m.content.strip()]
    if not user_turns and not sticky_no_advice:
        return None
    snippets = [t[:140].replace("\n", " ") for t in user_turns[-3:]]
    parts = []
    if snippets:
        parts.append("Earlier user shared: " + " | ".join(snippets))
    if sticky_no_advice or explicit_need == "wants_to_be_heard":
        parts.append("Active preference: user wants to be heard without unsolicited advice.")
    return " ".join(parts) if parts else None


def classify_intent_and_preferences(
    request: ChatRequest,
    possible_signals: list[str],
    history: list[ChatMessage] | None = None,
) -> IntentResult:
    """Determine conversational intent and carry forward explicit user preferences."""
    active_history = history if history is not None else request.conversation_history
    lower = normalize_informal_text(request.message)
    words = re.findall(r"[\w\u0900-\u097f']+", lower)

    wants_presence_only = any(cue in lower for cue in _PRESENCE_ONLY_CUES) or lower in {"...", "..", "."}
    explicit_rehearsal_now = any(cue in lower for cue in _NEED_CUES["rehearsal"])
    explicit_no_advice_now = any(cue in lower for cue in _NO_ADVICE_CUES)
    explicit_advice_now = (not explicit_rehearsal_now) and (not explicit_no_advice_now) and any(
        cue in lower for cue in _NEED_CUES["practical_guidance"]
    )
    wants_honest_challenge = any(cue in lower for cue in _HONEST_CHALLENGE_CUES)
    wants_perspective = any(cue in lower for cue in _PERSPECTIVE_CUES)
    is_celebration_turn = (
        any(cue in lower for cue in _CELEBRATION_CUES)
        and "sadness" not in possible_signals
        and "anxiety_panic" not in possible_signals
        and "anger_frustration" not in possible_signals
    )

    # Carry forward active-session explicit preference unless user overrides it now
    sticky_no_advice = False
    sticky_need: str | None = None
    if not explicit_advice_now and not wants_honest_challenge:
        for msg in reversed(active_history[-8:]):
            if msg.role != "user":
                continue
            prev_lower = normalize_informal_text(msg.content)
            if any(cue in prev_lower for cue in _NEED_CUES["practical_guidance"]):
                break
            if any(cue in prev_lower for cue in _NO_ADVICE_CUES):
                sticky_no_advice = True
                sticky_need = "wants_to_be_heard"
                break

    wants_no_advice = explicit_no_advice_now or sticky_no_advice
    advice_preference: AdvicePreference = (
        "avoid"
        if wants_no_advice
        else "requested"
        if explicit_advice_now
        else "open"
        if request.mode in ("coach", "straight")
        else "unspecified"
    )

    explicit_user_need: str | None = None
    if wants_presence_only:
        explicit_user_need = "quiet_presence"
    elif wants_no_advice:
        explicit_user_need = "wants_to_be_heard"
    elif wants_honest_challenge:
        explicit_user_need = "honest_feedback"
    elif explicit_advice_now:
        explicit_user_need = "practical_steps"
    elif wants_perspective:
        explicit_user_need = "perspective"
    elif is_celebration_turn:
        explicit_user_need = "celebration"
    elif sticky_need:
        explicit_user_need = sticky_need

    is_affirmative_continuation = bool(active_history) and len(words) <= 8 and any(
        cue in lower for cue in _AFFIRMATIVE_CONTINUATIONS
    )

    explicit_preferences = {
        "requested_mode": request.mode,
        "tone_intensity": request.tone_intensity,
        "remember_session": request.remember_session,
        "explicit_support_need": request.explicit_support_need,
        "wants_no_advice": wants_no_advice,
        "wants_presence_only": wants_presence_only,
        "wants_honest_challenge": wants_honest_challenge,
        "wants_perspective": wants_perspective,
        "is_celebration": is_celebration_turn,
        "reaffirmed_previous_need": is_affirmative_continuation and bool(sticky_no_advice),
    }

    inferred_need: SupportNeed | None = request.explicit_support_need
    if inferred_need is None:
        if wants_no_advice or wants_presence_only:
            inferred_need = "listening"
        elif explicit_advice_now:
            inferred_need = "practical_guidance"
        elif wants_honest_challenge or wants_perspective:
            inferred_need = "reflection"
        elif is_celebration_turn:
            inferred_need = "listening"
        else:
            for need, cues in _NEED_CUES.items():
                if any(cue in lower for cue in cues):
                    inferred_need = need
                    break

    if inferred_need is None and is_affirmative_continuation and active_history:
        # Anchor continuation in previous user turns instead of resetting
        for msg in reversed(active_history[-6:]):
            if msg.role != "user":
                continue
            prev_lower = normalize_informal_text(msg.content)
            for need, cues in _NEED_CUES.items():
                if any(cue in prev_lower for cue in cues):
                    inferred_need = need
                    break
            if inferred_need is not None:
                break
        if inferred_need is None and possible_signals != ["unclear_or_neutral"]:
            inferred_need = "listening"

    if inferred_need is None:
        if request.mode in ("quiet", "calm", "care", "soft"):
            inferred_need = "grounding" if "anxiety_panic" in possible_signals else "listening"
        elif "anxiety_panic" in possible_signals and "overwhelm" in possible_signals:
            inferred_need = "grounding"
        elif request.mode in ("coach", "straight", "rage", "angry"):
            inferred_need = "practical_guidance"
        elif request.mode == "rehearsal":
            inferred_need = "rehearsal"
        else:
            inferred_need = "reflection"

    intent_map: dict[SupportNeed, ConversationalIntent] = {
        "listening": "presence_only" if wants_presence_only else ("celebration" if is_celebration_turn else "venting"),
        "reflection": "reflection",
        "grounding": "grounding",
        "practical_guidance": "practical_guidance",
        "rehearsal": "rehearsal",
    }
    intent: ConversationalIntent = intent_map[inferred_need]
    has_only_neutral = possible_signals == ["unclear_or_neutral"]
    if (
        len(words) <= 2
        and has_only_neutral
        and not request.explicit_support_need
        and not is_affirmative_continuation
        and not wants_presence_only
    ):
        intent = "unclear"

    return IntentResult(
        conversational_intent=intent,
        support_need=inferred_need,
        explicit_user_need=explicit_user_need,
        advice_preference=advice_preference,
        recent_context_summary=_build_session_summary(
            active_history,
            sticky_no_advice=wants_no_advice,
            explicit_need=explicit_user_need,
        ),
        questions_already_asked=_extract_questions_asked(active_history),
        explicit_preferences=explicit_preferences,
    )
