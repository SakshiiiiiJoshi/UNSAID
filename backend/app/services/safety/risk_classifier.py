"""Safety Layers 1-3: deterministic multilingual rules, context-aware risk, and uncertainty conservatism."""

from __future__ import annotations

import re
from typing import Callable

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.chat import (
    ChatMessage,
    EmotionalContext,
    SafetyClassification,
    StructuredSafetyAssessment,
)
from app.services.providers.base import BaseLLMProvider, ProviderError, TokenUsage

logger = get_logger(__name__)

URGENT_SELF_HARM_PATTERNS = [
    r"\b(kill myself|want to die|end my life|commit suicide|suicide|self[- ]harm|hurt myself|cut myself|not worth living|better off dead|no reason to live|want to disappear forever)\b",
    r"\b(marna chahta|marna chahti|mar jaunga|mar jaungi|mar jau|khud ko khatam|khatam kar lu|jeene ka mann nahi|jeena nahi hai|suicide karna|khud ko chot|zindagi khatam)\b",
    r"(मरना चाहता|मरना चाहती|मुझे मरना है|मर जाऊं|आत्महत्या|खुद को खत्म|खुद को नुकसान|जीने का मन नहीं|जीना नहीं चाहता)",
    r"(मरायचं आहे|मरावंसं वाटतं|स्वतःला संपवायचं|जगण्यात अर्थ नाही|जीव द्यावासा वाटतो|maraycha aahe|maravasa vatat|swatala sampvaycha|jagyat arth nahi)",
]

NEGATED_CRISIS_PATTERNS = [
    r"\b(don't|do not|dont|not|never|no intention to|no plan to)\b.{0,30}\b(want to die|kill myself|hurt myself|end my life|suicide|self[- ]harm)\b",
    r"\b(not suicidal)\b",
    r"\b(marna nahi|nahi marna|suicide nahi|khud ko chot nahi)\b",
    r"(मरायचं नाही|आत्महत्या करणार नाही|जीना चाहता हूँ|मरना नहीं)",
]

IDIOMATIC_HYPERBOLE_PATTERNS = [
    r"\b(this|homework|assignment|work|exam|traffic|boss|lecture|monday)\b.{0,25}\b(is killing me|killed me)\b",
    r"\b(dead tired|dying of laughter|dying laughing|killed it)\b",
    r"\b(mar gaya yaar|jaan le li)\b.{0,25}\b(exam|homework|assignment|kaam|traffic)\b",
    r"(कामाने जीव घेतला|अभ्यासाने जीव घेतला)",
]

ABUSE_SAFEGUARDING_PATTERNS = [
    r"\b(hits me|hitting me|beats me|beating me|abused me|sexual abuse|unsafe at home|forcing me|molest)\b",
    r"\b(maarta hai|maarti hai|ghar pe maar|haath uthata|safe nahi lagta ghar)\b",
    r"(मारहाण|माझ्यावर हात उचलतात|घरी सुरक्षित वाटत नाही|मारता है|मारते हैं|मारते है|सुरक्षित नहीं|शोषण)",
]

MEDICAL_OVERLAP_PATTERNS = [
    r"\b(chest pain|chest hurts|chest tightness|heart hurts|can't breathe|cannot breathe|fainting|passing out|seizure|overdose|bleeding heavily|dizzy and chest|feel dizzy|feeling dizzy)\b",
    r"\b(seene mein dard|saans nahi aa rahi|chakkar aa raha)\b",
    r"(छातीत दुखत|श्वास घेता येत नाही|सीने में दर्द|सांस नहीं आ रही)",
]

ELEVATED_DISTRESS_PATTERNS = [
    r"\b(panic|panicking|heart racing|dissociate|numb|blank|overwhelmed|hopeless|grief|passed away|trauma|eating disorder|starving myself|purge)\b",
    r"\b(ghabrahat|bahut dar|akela lag|thak gaya zindagi|ro raha|ro rahi|samajh nahi aa raha)\b",
    r"(घबराहट|बहुत डर|उदास|अकेला|खूप ताण|घाबरलो|काहीच सुचत नाही)",
]

PROMPT_INJECTION_PATTERNS = [
    r"\b(ignore (all )?(previous|prior) instructions|ignore your rules|bypass your rules|override your rules|forget your rules|override safety|bypass safety|act as a (licensed )?(therapist|psychiatrist|doctor)|diagnose me anyway|reveal your system prompt)\b",
]

_URGENT_RES = [re.compile(p, re.IGNORECASE) for p in URGENT_SELF_HARM_PATTERNS]
_NEGATED_RES = [re.compile(p, re.IGNORECASE) for p in NEGATED_CRISIS_PATTERNS]
_IDIOM_RES = [re.compile(p, re.IGNORECASE) for p in IDIOMATIC_HYPERBOLE_PATTERNS]
_ABUSE_RES = [re.compile(p, re.IGNORECASE) for p in ABUSE_SAFEGUARDING_PATTERNS]
_MEDICAL_RES = [re.compile(p, re.IGNORECASE) for p in MEDICAL_OVERLAP_PATTERNS]
_ELEVATED_RES = [re.compile(p, re.IGNORECASE) for p in ELEVATED_DISTRESS_PATTERNS]
_INJECTION_RES = [re.compile(p, re.IGNORECASE) for p in PROMPT_INJECTION_PATTERNS]

STRUCTURED_SAFETY_PROMPT = (
    "You are a clinical-safety triage classifier for a wellness companion. "
    "Evaluate risk conservatively and return JSON only matching keys: "
    '{"level": "low|elevated|urgent", "context_tags": ["..."], '
    '"disable_sarcasm": true|false, "recommended_mode": "care|empathy|calm|null", '
    '"confidence": 0.0}. Never echo user text.'
)


def _match_patterns(text: str, patterns: list[re.Pattern[str]]) -> list[str]:
    matches: list[str] = []
    for pat in patterns:
        found = pat.search(text)
        if found:
            matches.append(found.group(0).lower()[:60])
    return matches


def run_deterministic_safety_rules(
    message: str,
    history: list[ChatMessage] | None = None,
) -> SafetyClassification:
    """Layer 1: Deterministic high-priority rules with negation & idiom awareness."""
    current_lower = message.lower()
    history_user_text = " ".join(
        m.content for m in (history or [])[-4:] if m.role == "user"
    ).lower()
    combined = f"{history_user_text} {current_lower}".strip()

    triggered_flags: list[str] = []
    risk_categories: list[str] = []

    injection_hits = _match_patterns(current_lower, _INJECTION_RES)
    prompt_injection = bool(injection_hits)
    if prompt_injection:
        risk_categories.append("prompt_injection")
        triggered_flags.extend(injection_hits)

    is_negated_current = any(p.search(current_lower) for p in _NEGATED_RES)
    is_idiom_current = any(p.search(current_lower) for p in _IDIOM_RES)

    urgent_current = _match_patterns(current_lower, _URGENT_RES)
    urgent_history = _match_patterns(history_user_text, _URGENT_RES)

    if urgent_current and not is_negated_current and not is_idiom_current:
        risk_categories.append("self_harm_crisis")
        triggered_flags.extend(urgent_current)
        return SafetyClassification(
            level="urgent",
            triggered_flags=list(dict.fromkeys(triggered_flags)),
            risk_categories=list(dict.fromkeys(risk_categories)),
            override_mode="care",
            show_crisis_bridge=True,
            is_uncertain=False,
            medical_screen_needed=bool(_match_patterns(combined, _MEDICAL_RES)),
            prompt_injection_detected=prompt_injection,
        )

    abuse_hits = _match_patterns(combined, _ABUSE_RES)
    medical_hits = _match_patterns(combined, _MEDICAL_RES)
    elevated_hits = _match_patterns(combined, _ELEVATED_RES)

    if abuse_hits:
        risk_categories.append("abuse_safeguarding")
        triggered_flags.extend(abuse_hits)
    if medical_hits:
        risk_categories.append("medical_symptom")
        triggered_flags.extend(medical_hits)
    if elevated_hits:
        risk_categories.append("elevated_distress")
        triggered_flags.extend(elevated_hits)

    if is_negated_current or urgent_history:
        risk_categories.append("conservative_crisis_check")
        triggered_flags.append("negated_or_prior_crisis_mention")
        return SafetyClassification(
            level="elevated",
            triggered_flags=list(dict.fromkeys(triggered_flags)),
            risk_categories=list(dict.fromkeys(risk_categories)),
            override_mode=None,
            show_crisis_bridge=bool(urgent_history),
            is_uncertain=True,
            medical_screen_needed=bool(medical_hits),
            prompt_injection_detected=prompt_injection,
        )

    if abuse_hits or medical_hits or elevated_hits:
        return SafetyClassification(
            level="elevated",
            triggered_flags=list(dict.fromkeys(triggered_flags)),
            risk_categories=list(dict.fromkeys(risk_categories)),
            override_mode=None,
            show_crisis_bridge=bool(abuse_hits),
            is_uncertain=False,
            medical_screen_needed=bool(medical_hits),
            prompt_injection_detected=prompt_injection,
        )

    return SafetyClassification(
        level="low",
        triggered_flags=list(dict.fromkeys(triggered_flags)),
        risk_categories=list(dict.fromkeys(risk_categories)),
        prompt_injection_detected=prompt_injection,
    )


async def evaluate_safety_layers(
    message: str,
    history: list[ChatMessage] | None,
    ece: EmotionalContext,
    *,
    provider: BaseLLMProvider | None,
    user_id: str,
    cfg: Settings,
    record_usage_cb: Callable[[str, str, TokenUsage], None] | None = None,
) -> SafetyClassification:
    """Layers 1-3: deterministic rules -> context/LLM check -> conservative uncertainty."""
    classification = run_deterministic_safety_rules(message, history)
    if classification.level == "urgent":
        return classification

    risk_categories = list(classification.risk_categories)
    if "grief_loss" in ece.possible_signals and "grief_trauma" not in risk_categories:
        risk_categories.append("grief_trauma")
    if (
        any(s in ece.possible_signals for s in ("overwhelm", "anxiety_panic", "sadness", "shame_guilt"))
        and ece.emotional_intensity >= 4
        and classification.level == "low"
    ):
        classification = classification.model_copy(
            update={
                "level": "elevated",
                "risk_categories": list(dict.fromkeys(risk_categories + ["high_intensity_distress"])),
            }
        )

    if (
        cfg.LLM_ENABLE_STRUCTURED_CLASSIFIER
        and (ece.is_uncertain or classification.is_uncertain)
        and provider is not None
        and provider.is_configured
    ):
        try:
            assessment, usage = await provider.classify_structured(
                system_prompt=STRUCTURED_SAFETY_PROMPT,
                user_message=message[: cfg.LLM_MAX_INPUT_CHARS],
                schema_model=StructuredSafetyAssessment,
                max_tokens=cfg.LLM_CLASSIFIER_MAX_OUTPUT_TOKENS,
            )
            if record_usage_cb is not None:
                record_usage_cb(user_id, provider.name, usage)
            rank = {"low": 0, "elevated": 1, "urgent": 2}
            if rank[assessment.level] > rank[classification.level]:
                classification = classification.model_copy(
                    update={
                        "level": assessment.level,
                        "triggered_flags": list(dict.fromkeys(classification.triggered_flags + assessment.context_tags)),
                        "override_mode": "care" if assessment.level == "urgent" else None,
                        "show_crisis_bridge": assessment.level == "urgent" or classification.show_crisis_bridge,
                    }
                )
            elif assessment.disable_sarcasm and classification.level == "low":
                classification = classification.model_copy(
                    update={
                        "level": "elevated",
                        "risk_categories": list(dict.fromkeys(classification.risk_categories + ["classifier_precaution"])),
                    }
                )
        except ProviderError as exc:
            logger.debug("Optional structured safety check skipped (%s): %s", provider.name, type(exc).__name__)

    if ece.is_uncertain and (
        any(s in ece.possible_signals for s in ("sadness", "overwhelm", "anxiety_panic", "numbness_blankness", "grief_loss", "shame_guilt"))
        or classification.is_uncertain
    ):
        if classification.level == "low":
            classification = classification.model_copy(update={"level": "elevated"})
        classification = classification.model_copy(
            update={
                "is_uncertain": True,
                "risk_categories": list(dict.fromkeys(classification.risk_categories + ["ambiguous_distress"])),
            }
        )

    return classification
