"""Post-generation conversational quality validator (separate from safety validation).

Detects mechanical paraphrasing, repetitive openings, repeated questions,
unsolicited advice, forced customer-support questions, leaked reasoning, and
overly long responses so the pipeline can perform at most one bounded retry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re

from app.schemas.chat import ChatMessage, EmotionalContext, SafetyClassification

_REPETITIVE_OPENING_PREFIXES = (
    "it sounds like",
    "it seems like",
    "that sounds like",
    "i hear that you",
    "i understand that you",
    "thank you for sharing",
    "i'm here to assist",
)

_GENERIC_SUPPORT_QUESTION_RE = re.compile(
    r"(is there anything (else |particular |specific )?(you('|’| a)d|you would|that's)?\s*"
    r"(like to talk about|want to share|contributing|on your mind)|"
    r"would you like to (tell me|share) (a little )?more|"
    r"how does that make you feel|"
    r"what else is on your mind)",
    re.IGNORECASE,
)

_UNSOLICITED_ADVICE_RE = re.compile(
    r"(\bhere are (some|a few) (steps|tips|ways)\b|"
    r"\byou (should|could|need to|might want to) try\b|"
    r"\bmy advice (would be|is)\b|"
    r"(?:^|\n)\s*(?:\d+\.|[-*])\s+\w+)",
    re.IGNORECASE,
)

_LEAKED_REASONING_RE = re.compile(
    r"(<think>|"
    r"^\s*\((?:responding|tone|note|in\s+[a-z]+)[^)]*\)|"
    r"\bthe user (just said|is feeling|mentioned|wants to)\b|"
    r"\b(user's current (query|phrase)|key constraints|my response plan|internal plan|critical guardrails|per unsaid rules)\b|"
    r"\blooking back at the (history|conversation)\b|"
    r"\baccording to my instructions\b|"
    r"\bconversational strategy\b)",
    re.IGNORECASE,
)

_ROBOTIC_FORMALITY_RE = re.compile(
    r"\b(i am here to assist you|thank you for reaching out|as an ai emotional support companion|"
    r"please do not hesitate to|i apologize for any inconvenience)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class QualityAssessment:
    passed: bool
    critical_issues: list[str] = field(default_factory=list)
    advisory_issues: list[str] = field(default_factory=list)
    feedback_hint: str = ""


def _normalize_tokens(text: str) -> set[str]:
    stop = {
        "i", "you", "the", "a", "an", "to", "is", "are", "was", "were", "that", "this",
        "it", "and", "or", "of", "in", "on", "for", "with", "me", "my", "your", "just",
    }
    tokens = set(re.findall(r"[a-z\u0900-\u097f']{2,}", text.lower()))
    return {t for t in tokens if t not in stop}


def _opening_stem(text: str, words: int = 4) -> str:
    cleaned = re.sub(r"[^a-z0-9\u0900-\u097f\s']", " ", text.lower()).strip()
    return " ".join(cleaned.split()[:words])


def _extract_questions(text: str) -> list[str]:
    parts = re.split(r"(?<=[?!.])\s+", text.strip())
    return [p.strip() for p in parts if p.strip().endswith("?") and len(p.strip()) >= 6]


_DISMISSIVE_ONE_LINERS = {
    "that's good to know.",
    "that's good to know",
    "good to know.",
    "good to know",
    "okay.",
    "okay",
    "got it.",
    "understood.",
}


def assess_response_quality(
    reply: str,
    *,
    user_message: str,
    history: list[ChatMessage],
    ece: EmotionalContext,
    safety: SafetyClassification,
) -> QualityAssessment:
    """Assess conversational naturalness and strategy adherence deterministically."""
    text = (reply or "").strip()
    if not text:
        return QualityAssessment(passed=False, critical_issues=["empty_reply"])

    # Never alter or reject urgent safety / crisis turns for stylistic reasons.
    if safety.level == "urgent":
        return QualityAssessment(passed=True)

    critical: list[str] = []
    advisory: list[str] = []
    hints: list[str] = []
    lower = text.lower()
    prior_assistant = [m.content.strip() for m in history if m.role == "assistant" and m.content.strip()][-3:]

    # 1. Repetitive boilerplate opening ("It sounds like...") or repeated opening across turns
    if any(lower.startswith(prefix) for prefix in _REPETITIVE_OPENING_PREFIXES):
        critical.append("repetitive_opening_template")
        hints.append("Do not begin with 'It sounds like', 'It seems like', or 'I hear that you'.")
    else:
        stem = _opening_stem(text)
        if stem and any(stem == _opening_stem(prev) for prev in prior_assistant):
            critical.append("repeated_opening_stem")
            hints.append(f"Open differently from your earlier turn (avoid starting with '{stem}').")

    # 2. Near-duplicate of an earlier assistant response
    for prev in prior_assistant:
        if SequenceMatcher(None, lower, prev.lower()).ratio() >= 0.72:
            critical.append("near_duplicate_response")
            hints.append("Respond to the new turn directly instead of repeating an earlier reply.")
            break

    # 3. Repeated question already asked earlier in conversation
    asked_before = ece.questions_already_asked or [
        q for prev in prior_assistant for q in _extract_questions(prev)
    ]
    current_questions = _extract_questions(text)
    for cq in current_questions:
        cq_tokens = _normalize_tokens(cq)
        for pq in asked_before:
            pq_tokens = _normalize_tokens(pq)
            overlap = (
                len(cq_tokens & pq_tokens) / max(1, len(cq_tokens | pq_tokens))
                if cq_tokens and pq_tokens
                else 0.0
            )
            if cq.lower() == pq.lower() or overlap >= 0.62:
                critical.append("repeated_question")
                hints.append("Do not re-ask a question you already asked earlier.")
                break
        if "repeated_question" in critical:
            break

    # 4. Question necessity enforcement & generic customer-support trailing questions
    max_q = ece.strategy_plan.max_questions if ece.strategy_plan is not None else 1
    if ece.question_necessity == "none" or max_q == 0:
        if current_questions:
            critical.append("forced_question_when_none_needed")
            hints.append("End cleanly with warmth or a grounded statement—do NOT ask any question.")
    elif _GENERIC_SUPPORT_QUESTION_RE.search(text):
        critical.append("generic_filler_question")
        hints.append("Drop generic 'anything else you want to talk about?' prompts.")

    # 5. Unsolicited advice when user wants to be heard / listening strategy
    allow_advice = ece.strategy_plan.allow_advice if ece.strategy_plan is not None else False
    if (not allow_advice or ece.advice_preference == "avoid") and _UNSOLICITED_ADVICE_RE.search(text):
        critical.append("unsolicited_advice")
        hints.append("Do not give advice, tips, or numbered steps; just listen and stay present.")

    # 6. Excessive paraphrasing of only the latest message without adding depth
    user_tokens = _normalize_tokens(user_message)
    reply_tokens = _normalize_tokens(text)
    if (
        len(user_tokens) >= 4
        and len(reply_tokens) <= len(user_tokens) + 4
        and len(user_tokens & reply_tokens) / len(user_tokens) >= 0.65
    ):
        advisory.append("heavy_paraphrasing")
        hints.append("Acknowledge the feeling in fresh words instead of echoing the user's phrasing.")

    # 7. Leaked reasoning / internal analysis / overly formal robotic tone
    if _LEAKED_REASONING_RE.search(text):
        critical.append("leaked_reasoning")
        hints.append("Speak directly to the user in second person; never expose internal notes or analysis.")
    if _ROBOTIC_FORMALITY_RE.search(text):
        critical.append("robotic_formality")
        hints.append("Avoid stiff customer-support phrases; use natural conversational wording.")

    # 8. Response length & overly-terse brush-off restraint
    word_count = len(text.split())
    if (word_count <= 2 or lower in _DISMISSIVE_ONE_LINERS) and ece.conversational_strategy not in (
        "quiet_presence",
        "safety_intervention",
    ):
        critical.append("overly_terse_reply")
        hints.append("Write 1-3 warm, grounded sentences that connect to what the user shared instead of a terse brush-off.")
    limit = 110 if ece.conversational_strategy == "quiet_presence" else 190 if not allow_advice else 250
    if word_count > limit:
        advisory.append("overly_long_response")
        hints.append(f"Keep the reply concise (under {limit} words) and natural.")

    passed = len(critical) == 0 and len(advisory) < 2
    dedup_hints = list(dict.fromkeys(hints))
    return QualityAssessment(
        passed=passed,
        critical_issues=critical,
        advisory_issues=advisory,
        feedback_hint=" ".join(dedup_hints),
    )
