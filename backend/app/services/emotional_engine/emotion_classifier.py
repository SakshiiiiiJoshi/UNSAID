"""Tentative, non-diagnostic emotion signal and language detection."""

from __future__ import annotations

from dataclasses import dataclass
import re

from app.schemas.chat import DetectedLanguage

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")

_MARATHI_MARKERS = {
    "मला", "आहे", "नाही", "काय", "वाटतं", "खूप", "झालं", "माझं", "माझ्या",
    "तुम्ही", "ऐक", "शांत", "भीती", "ताण", "घरी", "मदत", "काही", "नाहीये",
    "mala", "aahe", "nahi", "vatat", "khup", "zala", "majha", "kahi",
}

_HINDI_DEVANAGARI_MARKERS = {
    "मुझे", "मैं", "है", "नहीं", "क्या", "लगता", "बहुत", "हुआ", "मेरा", "मेरी",
    "आप", "सुनो", "शांत", "डर", "तनाव", "घर", "मदद", "कुछ", "हूँ", "रहा", "रही",
}

_HINGLISH_MARKERS = {
    "yaar", "mujhe", "bahut", "bohot", "kya", "nahi", "karu", "karoon",
    "samajh", "mann", "lag", "raha", "rahi", "hoon", "hu", "thak", "gaya",
    "gayi", "dar", "bura", "bas", "sirf", "sun", "suno", "batao", "madad",
    "kuch", "samjhao", "bol", "ghabrahat", "pareshaan",
}

_SIGNAL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "overwhelm": (
        "overwhelmed", "too much", "drowning", "can't cope", "everything at once",
        "pareshaan", "samajh nahi aa raha", "bahut zyada", "bohot ho gaya",
        "परेशान", "बहुत ज़्यादा", "समझ नहीं आ रहा", "खूप ताण", "डोकं सुन्न",
    ),
    "sadness": (
        "sad", "crying", "cry", "heartbroken", "lonely", "empty", "low", "down",
        "udas", "udaas", "rona", "akela", "akeli", "dukhi",
        "उदास", "रोने", "अकेला", "अकेली", "दुःख", "वाईट वाटतं", "एकटं",
    ),
    "anxiety_panic": (
        "anxious", "anxiety", "panic", "panicking", "racing heart", "heart racing",
        "shaky", "trembling", "scared", "terrified", "nervous",
        "ghabrahat", "ghabra", "dar lag raha", "bechain",
        "घबराहट", "डर लग", "बेचैन", "भीती", "धडधड", "घाबरल्यासारखं",
    ),
    "anger_frustration": (
        "angry", "furious", "mad", "pissed", "frustrated", "annoyed", "hate this",
        "gussa", "chid", "chidh", "dimag kharab",
        "गुस्सा", "चिढ़", "राग", "चिडचिड", "डोकं फिरलं",
    ),
    "numbness_blankness": (
        "numb", "blank", "empty mind", "dissociate", "disconnected", "frozen", "idk",
        "sunn", "kuch feel nahi", "blank ho gaya",
        "सुन्न", "कुछ महसूस नहीं", "बधिर", "काहीच वाटत नाही",
    ),
    "exhaustion": (
        "exhausted", "tired", "drained", "burned out", "burnt out", "can't sleep",
        "thak gaya", "thak gayi", "thakan", "neend nahi",
        "थक गया", "थक गई", "थकान", "दमलो", "थकलो", "झोप येत नाही",
    ),
    "grief_loss": (
        "grief", "died", "passed away", "lost my", "funeral", "mourning",
        "guzar", "inteqal", "नहीं रहे", "गेले", "मृत्यू",
    ),
    "shame_guilt": (
        "ashamed", "guilty", "worthless", "failure", "disappointed in myself",
        "sharm", "bekar", "nakara", "गलती मेरी", "लाज", "अपयश",
    ),
}

_INTENSIFIER_WORDS = (
    "very", "so", "extremely", "really", "completely", "totally", "too much",
    "bahut", "bohot", "zyada", "bilkul", "khup", "खूप", "बहुत", "अतिशय",
)


@dataclass(frozen=True)
class EmotionSignalResult:
    possible_signals: list[str]
    emotional_intensity: int
    language_detected: DetectedLanguage


def detect_language(text: str) -> DetectedLanguage:
    """Heuristically identify English, Hindi, Marathi, or Hinglish."""
    lower = text.lower()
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
    return "unknown"


def classify_emotion_signals(text: str) -> EmotionSignalResult:
    """Extract tentative emotional signals and intensity without diagnosing."""
    lower = text.lower()
    words = re.findall(r"[\w\u0900-\u097f']+", lower)
    language = detect_language(text)

    signals = [
        signal_name
        for signal_name, phrases in _SIGNAL_KEYWORDS.items()
        if any(phrase in lower for phrase in phrases)
    ]

    intensity = 2
    if signals:
        intensity = 3
    if any(w in lower for w in _INTENSIFIER_WORDS) or text.count("!") >= 2:
        intensity = min(5, intensity + 1)
    if any(s in signals for s in ("anxiety_panic", "overwhelm", "grief_loss")) and intensity >= 3:
        intensity = min(5, intensity + 1)
    if not signals and len(words) <= 4:
        intensity = 1

    return EmotionSignalResult(
        possible_signals=signals or ["unclear_or_neutral"],
        emotional_intensity=intensity,
        language_detected=language,
    )
