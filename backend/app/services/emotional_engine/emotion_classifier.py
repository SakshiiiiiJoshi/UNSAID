"""Tentative, non-diagnostic emotion signal, topic, and language detection."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable

from app.schemas.chat import ChatMessage, DetectedLanguage

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")

_TYPO_MAP = {
    "vwey": "very",
    "vrry": "very",
    "rely": "really",
    "rlly": "really",
    "plz": "please",
    "pls": "please",
    "cuz": "because",
    "bcuz": "because",
    "coz": "because",
    "bcoz": "because",
    "couldnt": "couldn't",
    "didnt": "didn't",
    "dont": "don't",
    "cant": "can't",
    "wont": "won't",
    "im": "i'm",
    "thak gya": "thak gaya",
    "thak gyi": "thak gayi",
    "bohot": "bahut",
    "bht": "bahut",
    "demotivated": "demotivated",
    "unmotivated": "demotivated",
}

_MARATHI_MARKERS = {
    "मला", "आहे", "नाही", "काय", "वाटतं", "खूप", "झालं", "माझं", "माझ्या",
    "तुम्ही", "ऐक", "शांत", "भीती", "ताण", "घरी", "मदत", "काही", "नाहीये",
    "भांडण", "एकटं", "दमलो", "थकलो", "फक्त", "राग", "खरं", "सांग", "माझी",
    "होती", "का", "चूक", "वादात", "सगळं", "अंगावर",
    "mala", "aahe", "nahi", "vatat", "khup", "zala", "majha", "kahi", "fakta",
}

_HINDI_DEVANAGARI_MARKERS = {
    "मुझे", "मैं", "है", "नहीं", "क्या", "लगता", "बहुत", "हुआ", "मेरा", "मेरी",
    "आप", "सुनो", "शांत", "डर", "तनाव", "घर", "मदद", "कुछ", "हूँ", "रहा", "रही",
    "लड़ाई", "उदास", "अकेला", "अकेली", "थक", "सिर्फ", "गुस्सा",
}

_HINGLISH_MARKERS = {
    "yaar", "mujhe", "bahut", "bohot", "kya", "nahi", "karu", "karoon",
    "samajh", "mann", "lag", "raha", "rahi", "hoon", "hu", "thak", "gaya",
    "gayi", "dar", "bura", "bas", "sirf", "sun", "suno", "batao", "madad",
    "kuch", "samjhao", "bol", "ghabrahat", "pareshaan", "jhagda", "ladai",
    "akela", "akeli", "kyu", "kyun", "acha", "achha", "khush", "mast",
    "waah", "jaan", "dimag", "kharab", "baat", "dost", "ne", "li",
}

_SIGNAL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "overwhelm": (
        "overwhelmed", "too much", "drowning", "can't cope", "everything at once",
        "pareshaan", "samajh nahi aa raha", "bahut zyada", "ho gaya",
        "परेशान", "बहुत ज़्यादा", "समझ नहीं आ रहा", "खूप ताण", "डोकं सुन्न",
    ),
    "sadness": (
        "sad", "crying", "cry", "heartbroken", "lonely", "empty", "low", "down",
        "demotivated", "hopeless", "disappointed", "hurt", "left out", "pointless",
        "udas", "udaas", "rona", "akela", "akeli", "dukhi", "bura lag",
        "उदास", "रोने", "अकेला", "अकेली", "दुःख", "वाईट वाटतं", "एकटं",
    ),
    "anxiety_panic": (
        "anxious", "anxiety", "panic", "panicking", "racing heart", "heart racing",
        "shaky", "trembling", "scared", "terrified", "nervous", "worried",
        "ghabrahat", "ghabra", "dar lag raha", "bechain",
        "घबराहट", "डर लग", "बेचैन", "भीती", "धडधड", "घाबरल्यासारखं",
    ),
    "anger_frustration": (
        "angry", "furious", "mad", "pissed", "frustrated", "annoyed", "hate this",
        "fight", "fought", "argument", "argued", "unfair", "irritated",
        "gussa", "chid", "chidh", "dimag kharab", "jhagda", "ladai", "bhandan",
        "गुस्सा", "चिढ़", "लड़ाई", "राग", "चिडचिड", "डोकं फिरलं", "भांडण",
    ),
    "numbness_blankness": (
        "numb", "blank", "empty mind", "dissociate", "disconnected", "frozen",
        "sunn", "kuch feel nahi", "blank ho gaya",
        "सुन्न", "कुछ महसूस नहीं", "बधिर", "काहीच वाटत नाही",
    ),
    "exhaustion": (
        "exhausted", "tired", "drained", "burned out", "burnt out", "can't sleep",
        "demotivated", "no energy", "unmotivated", "fed up", "fried",
        "thak gaya", "thak gayi", "thakan", "neend nahi", "mann nahi",
        "थक गया", "थक गई", "थकान", "दमलो", "थकलो", "झोप येत नाही",
    ),
    "grief_loss": (
        "grief", "died", "passed away", "lost my", "funeral", "mourning",
        "guzar", "inteqal", "नहीं रहे", "गेले", "मृत्यू",
    ),
    "shame_guilt": (
        "ashamed", "guilty", "worthless", "failure", "disappointed in myself", "regret",
        "sharm", "bekar", "nakara", "गलती मेरी", "लाज", "अपयश",
    ),
    "positive_pride": (
        "good news", "excited", "proud", "got selected", "got the job", "passed",
        "achieved", "relieved", "happy", "won", "finally did it", "great day",
        "khush", "mast", "badhiya", "select ho", "pass ho", "खुश", "खूप छान", "आनंद",
    ),
}

_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "interpersonal_conflict": (
        "fight", "fought", "argument", "argued", "someone", "friend", "partner", "parents",
        "mom", "dad", "mistake", "boundary", "yelled", "jhagda", "ladai", "bhandan", "लड़ाई", "भांडण",
    ),
    "academic_work_stress": (
        "exam", "exams", "study", "studying", "assignment", "college", "school", "grade",
        "deadline", "work", "boss", "project", "interview", "padhai", "अभ्यास", "परीक्षा",
    ),
    "demotivation_burnout": (
        "demotivated", "unmotivated", "burnt out", "burned out", "drained", "no energy",
        "exhausted", "tired", "mann nahi", "थक",
    ),
    "loneliness_connection": (
        "lonely", "alone", "nobody", "no one", "heard", "isolate", "left out", "akela", "akeli", "अकेला", "एकटं",
    ),
    "positive_milestone": (
        "good news", "got selected", "passed", "promoted", "won", "proud", "excited", "happy", "khush", "छान",
    ),
    "anxiety_overwhelm": (
        "panic", "anxious", "overwhelmed", "racing heart", "can't breathe", "ghabrahat", "घबराहट", "भीती",
    ),
}

_INTENSIFIER_WORDS = (
    "very", "so", "extremely", "really", "completely", "totally", "too much",
    "bahut", "zyada", "bilkul", "khup", "खूप", "बहुत", "अतिशय",
)


@dataclass(frozen=True)
class EmotionSignalResult:
    possible_signals: list[str]
    emotional_intensity: int
    language_detected: DetectedLanguage
    conversation_topic: str = "general"


def normalize_informal_text(text: str) -> str:
    """Normalize common informal spelling/typos internally for robust signal matching."""
    lower = text.strip().lower()
    # Collapse 3+ repeated letters (e.g. 'yessss' -> 'yess', 'soooo' -> 'soo')
    collapsed = re.sub(r"([a-z])\1{2,}", r"\1\1", lower)
    for bad, good in _TYPO_MAP.items():
        collapsed = re.sub(rf"\b{re.escape(bad)}\b", good, collapsed)
    return collapsed


def detect_language(text: str, history: Iterable[ChatMessage] | None = None) -> DetectedLanguage:
    """Heuristically identify English, Hindi, Marathi, or Hinglish."""
    lower = normalize_informal_text(text)
    tokens = set(re.findall(r"[\w\u0900-\u097f]+", lower))
    has_devanagari = bool(_DEVANAGARI_RE.search(text))
    mr_hits = len(tokens & _MARATHI_MARKERS)
    hi_hits = len(tokens & _HINDI_DEVANAGARI_MARKERS)
    hinglish_hits = len(tokens & _HINGLISH_MARKERS)

    if has_devanagari:
        if mr_hits > hi_hits:
            return "mr"
        if hi_hits > 0:
            return "hi"
        return "mixed"
    if mr_hits >= 2 and hinglish_hits == 0:
        return "mr"
    if hinglish_hits >= 1 or mr_hits >= 1:
        return "hinglish"
    if re.search(r"[a-zA-Z]", text):
        return "en"
    if history:
        for msg in reversed(list(history)):
            if msg.role == "user" and msg.content.strip():
                return detect_language(msg.content, history=None)
    return "unknown"


def detect_conversation_topic(
    text: str,
    signals: list[str],
    history: list[ChatMessage] | None = None,
) -> str:
    """Derive a concise non-diagnostic topic label from current + recent user turns."""
    combined = normalize_informal_text(text)
    for topic, cues in _TOPIC_KEYWORDS.items():
        if any(cue in combined for cue in cues):
            return topic
    if history:
        recent_user = " ".join(
            normalize_informal_text(m.content) for m in history[-6:] if m.role == "user"
        )
        for topic, cues in _TOPIC_KEYWORDS.items():
            if any(cue in recent_user for cue in cues):
                return topic
    if "positive_pride" in signals:
        return "positive_milestone"
    if "anger_frustration" in signals:
        return "interpersonal_conflict"
    if "exhaustion" in signals:
        return "demotivation_burnout"
    return "general"


def _extract_signals_single(text: str) -> list[str]:
    lower = normalize_informal_text(text)
    return [
        signal_name
        for signal_name, phrases in _SIGNAL_KEYWORDS.items()
        if any(phrase in lower for phrase in phrases)
    ]


def classify_emotion_signals(
    text: str,
    history: list[ChatMessage] | None = None,
) -> EmotionSignalResult:
    """Extract tentative emotional signals and intensity without diagnosing."""
    lower = normalize_informal_text(text)
    words = re.findall(r"[\w\u0900-\u097f']+", lower)
    language = detect_language(text, history=history)

    signals = _extract_signals_single(text)

    # Carry forward active signals on brief multi-turn confirmations ("yesss thats why i came here", "haan yaar")
    is_continuation = bool(history) and len(words) <= 8 and not signals
    if is_continuation:
        for msg in reversed(history[-6:]):
            if msg.role == "user":
                prior = _extract_signals_single(msg.content)
                if prior:
                    signals = prior
                    break

    intensity = 2
    if signals and signals != ["positive_pride"]:
        intensity = 3
    if any(w in lower for w in _INTENSIFIER_WORDS) or text.count("!") >= 2:
        intensity = min(5, intensity + 1)
    if any(s in signals for s in ("anxiety_panic", "overwhelm", "grief_loss")) and intensity >= 3:
        intensity = min(5, intensity + 1)
    if not signals and len(words) <= 4 and not history:
        intensity = 1

    topic = detect_conversation_topic(text, signals, history=history)

    return EmotionSignalResult(
        possible_signals=signals or ["unclear_or_neutral"],
        emotional_intensity=intensity,
        language_detected=language,
        conversation_topic=topic,
    )
