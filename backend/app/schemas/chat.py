from pydantic import BaseModel, Field, model_validator
from typing import Optional, Literal, List
from datetime import datetime


# --- Safety levels from safety.md ---
SafetyLevel = Literal["low", "elevated", "urgent"]

# --- Companion modes (canonical modes.md + legacy blueprint aliases preserved) ---
CompanionMode = Literal[
    "soft", "straight", "coach", "fire",
    "sarcastic_light", "quiet", "rehearsal",
    "care", "empathy", "rage", "angry", "sarcastic", "calm", "auto",
]

ProviderName = Literal["gemini", "groq", "nvidia", "ollama"]

SupportNeed = Literal["listening", "reflection", "grounding", "practical_guidance", "rehearsal"]
ConversationalStrategy = Literal[
    "active_listening",
    "emotional_reflection",
    "gentle_exploration",
    "perspective_building",
    "constructive_challenge",
    "practical_problem_solving",
    "quiet_presence",
    "conversation_rehearsal",
    "grounding",
    "celebration",
    "safety_intervention",
]
ConversationalIntent = Literal[
    "venting", "reflection", "grounding", "practical_guidance", "rehearsal", "presence_only", "celebration", "unclear"
]
AdvicePreference = Literal["avoid", "open", "requested", "unspecified"]
QuestionNecessity = Literal["none", "optional", "clarifying"]
DetectedLanguage = Literal["en", "hi", "mr", "hinglish", "mixed", "unknown"]


class ChatMessage(BaseModel):
    """A single message in the conversation."""
    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: Optional[datetime] = None


class ChatRequest(BaseModel):
    """Incoming chat request from the client."""
    message: str = Field(..., min_length=1, max_length=5000)
    mode: CompanionMode = Field("soft", description="Active companion personality")
    tone_intensity: int = Field(3, ge=1, le=5, description="1=gentle, 5=direct")
    conversation_history: List[ChatMessage] = Field(
        default_factory=list,
        description="Recent messages for context (client-managed, not server-stored)"
    )
    remember_session: bool = Field(
        True, description="False = 'Do not remember this chat' toggle"
    )
    provider: Optional[ProviderName] = Field(
        None, description="Optional explicit LLM provider override (no silent cross-cloud fallback)"
    )
    model: Optional[str] = Field(
        None, max_length=120, description="Optional model identifier override for selected provider"
    )
    explicit_support_need: Optional[SupportNeed] = Field(
        None, description="Optional explicit user request for listening/reflection/grounding/guidance/rehearsal"
    )
    region: Optional[str] = Field(
        None, max_length=16, description="Optional crisis resource region code (e.g. IN, GLOBAL)"
    )
    selected_memories: List[str] = Field(
        default_factory=list,
        max_length=5,
        description="Optional decrypted Vault excerpts explicitly selected by user for this turn only",
    )
    memory_consent_acknowledged: bool = Field(
        False,
        description="Must be True whenever selected_memories is non-empty (acknowledges provider plaintext disclosure)",
    )

    @model_validator(mode="after")
    def _enforce_memory_sharing_consent(self) -> "ChatRequest":
        cleaned = [m.strip()[:1500] for m in self.selected_memories if m and m.strip()]
        self.selected_memories = cleaned
        if self.selected_memories and not self.memory_consent_acknowledged:
            raise ValueError(
                "memory_consent_acknowledged must be True before sharing selected Vault memories with AI."
            )
        return self


class InternalStrategyPlan(BaseModel):
    """Internal non-diagnostic response plan produced by ECE before styling."""
    strategy_name: str
    conversational_strategy: ConversationalStrategy = "active_listening"
    primary_goal: str
    pacing: Literal["minimal", "unhurried", "gentle", "steady", "direct"] = "gentle"
    allow_advice: bool = False
    allow_motivational_framing: bool = False
    max_questions: int = Field(default=1, ge=0, le=2)
    question_necessity: QuestionNecessity = "optional"
    advice_preference: AdvicePreference = "unspecified"
    avoid: List[str] = Field(default_factory=list)


class EmotionalContext(BaseModel):
    """Non-diagnostic structured emotional & conversational context (ECE output)."""
    possible_signals: List[str] = Field(default_factory=list)
    conversational_intent: ConversationalIntent = "unclear"
    emotional_intensity: int = Field(default=2, ge=1, le=5)
    support_need: SupportNeed = "listening"
    support_strategy: str = "listen_and_validate"
    conversational_strategy: ConversationalStrategy = "active_listening"
    strategy_plan: Optional[InternalStrategyPlan] = None
    conversation_topic: Optional[str] = None
    explicit_user_need: Optional[str] = None
    advice_preference: AdvicePreference = "unspecified"
    question_necessity: QuestionNecessity = "optional"
    recent_context_summary: Optional[str] = None
    questions_already_asked: List[str] = Field(default_factory=list)
    uncertainty: float = Field(default=0.0, ge=0.0, le=1.0)
    is_uncertain: bool = False
    uncertainty_reason: Optional[str] = None
    language_detected: DetectedLanguage = "unknown"
    explicit_preferences: dict = Field(default_factory=dict)
    non_diagnostic_note: str = (
        "Possible conversational signals only; not a clinical assessment or diagnosis."
    )


class StructuredECERefinement(BaseModel):
    """Lightweight structured classifier output for ambiguous/uncertain context."""
    possible_signals: List[str] = Field(default_factory=list)
    conversational_intent: ConversationalIntent = "unclear"
    support_need: SupportNeed = "listening"
    emotional_intensity: int = Field(default=2, ge=1, le=5)
    uncertainty: float = Field(default=0.5, ge=0.0, le=1.0)


class CrisisResource(BaseModel):
    """Verified regional human support contact."""
    name: str
    contact: str
    availability: str


class HelpNowResponse(BaseModel):
    """Independent LLM-free Help Now crisis & grounding support payload."""
    region: str
    title: str = "You do not have to carry this alone."
    grounding_steps: List[str]
    resources: List[CrisisResource]
    requires_llm: bool = False
    disclaimer: str = (
        "UNSAID is an emotional support companion, not a medical or emergency service. "
        "Please contact a human helpline or emergency responder if you feel unsafe."
    )


class SafetyClassification(BaseModel):
    """Output of the layered safety router — evaluated before every response."""
    level: SafetyLevel
    triggered_flags: List[str] = Field(default_factory=list)
    risk_categories: List[str] = Field(default_factory=list)
    override_mode: Optional[CompanionMode] = Field(
        None, description="If urgent -> forced Safe Mode"
    )
    show_crisis_bridge: bool = False
    is_uncertain: bool = False
    medical_screen_needed: bool = False
    prompt_injection_detected: bool = False


class StructuredSafetyAssessment(BaseModel):
    """Structured classifier schema returned by classifier models (no message text)."""
    level: SafetyLevel = "low"
    context_tags: List[str] = Field(default_factory=list)
    disable_sarcasm: bool = False
    recommended_mode: Optional[CompanionMode] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class TokenUsageMetadata(BaseModel):
    """Aggregate token metadata without conversation content."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatResponse(BaseModel):
    """Response returned to the client."""
    reply: str
    mode_used: CompanionMode
    safety: SafetyClassification
    emotional_context: Optional[EmotionalContext] = None
    support_strategy: Optional[str] = None
    help_now: Optional[HelpNowResponse] = None
    provider_used: str = "deterministic_safe"
    model_used: Optional[str] = None
    inference_location: Literal["cloud", "on_device", "local_fallback"] = "local_fallback"
    fallback_used: bool = False
    retrieved_knowledge_ids: List[str] = Field(default_factory=list)
    usage: Optional[TokenUsageMetadata] = None
    privacy_receipt: Optional[dict] = Field(
        None, description="Populated after sensitive sessions"
    )


# --- Check-in (from blueprint section 4.2) ---

class CheckInRequest(BaseModel):
    """10-20 second emotional check-in. Measures state, not identity."""
    mind: Literal["heavy", "restless", "numb", "okay"]
    body: Literal["tight", "shaky", "nauseous", "tired", "okay"]
    need: Literal["comfort", "clarity", "action", "company", "space"]
    safety: Literal["safe", "unsure", "unsafe"]
    note: Optional[str] = Field(None, max_length=500, description="Optional free text")
    allow_persistence: bool = Field(
        True,
        description="Per-submit save permission; server persists only when global flag, account consent, and allow_persistence are True",
    )


class CheckInResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    mind: str
    body: str
    need: str
    safety: str
    note: Optional[str] = None
    persisted: bool = True
    help_now: Optional[HelpNowResponse] = None
    created_at: datetime


class WeeklyPatternCard(BaseModel):
    """Non-diagnostic, evidence-linked weekly pattern observation."""
    title: str
    observation: str
    count: int
    evidence_checkin_ids: List[str] = Field(default_factory=list)


class WeeklyPatternsResponse(BaseModel):
    days: int = 7
    total_checkins: int = 0
    tracking_enabled: bool = True
    patterns: List[WeeklyPatternCard] = Field(default_factory=list)
    non_diagnostic_note: str = (
        "Descriptive patterns from your recent check-ins only — never a diagnosis or mood score."
    )


# --- Blank Mode ("I Am Blank" Toolkit from features.md) ---

BlankModeTool = Literal["say_it_for_me", "give_options", "one_question", "body_first", "stay_with_me"]


class BlankModeOption(BaseModel):
    id: str
    label: str
    text: str


class BlankModeRequest(BaseModel):
    tool: BlankModeTool = "one_question"
    fragment: Optional[str] = Field(None, max_length=1000, description="Optional short words or fragment")
    tone_preference: Literal["short", "honest", "boundary", "formal", "affectionate"] = "short"
    stay_with_me: bool = False
    provider: Optional[ProviderName] = None
    region: Optional[str] = Field(None, max_length=16)


class BlankModeResponse(BaseModel):
    tool: BlankModeTool
    prompt: str
    options: List[BlankModeOption] = Field(default_factory=list)
    grounding_cue: Optional[str] = None
    stay_active: bool = False
    safety: SafetyClassification
    help_now: Optional[HelpNowResponse] = None
    provider_used: str = "deterministic_safe"
    inference_location: Literal["cloud", "on_device", "local_fallback"] = "local_fallback"
    fallback_used: bool = False


# --- Rehearsal (Conversation Gym from features.md) ---

class RehearsalSetup(BaseModel):
    """Setup and turn payload for the Conversation Gym / Rehearsal mode."""
    person: str = Field(..., min_length=1, max_length=100, description="e.g. friend, parent, professor, partner")
    goal: str = Field(..., min_length=1, max_length=500, description="What the user wants to achieve")
    emotional_intensity: int = Field(3, ge=1, le=5)
    feared_response: Optional[str] = Field(
        None, max_length=500, description="What they fear the other person will say"
    )
    user_message: Optional[str] = Field(
        None, max_length=2000, description="Optional user turn during ongoing rehearsal"
    )
    conversation_history: List[ChatMessage] = Field(
        default_factory=list, description="Client-managed prior rehearsal turns"
    )
    coach_pause: bool = Field(
        False, description="Pause simulation for gentle coaching feedback and phrasing ideas"
    )
    export_phrasing: bool = Field(
        False, description="Include exportable boundary/opening phrasing templates"
    )
    provider: Optional[ProviderName] = Field(
        None, description="Optional explicit LLM provider override"
    )
    model: Optional[str] = Field(
        None, max_length=120, description="Optional model identifier override"
    )
    region: Optional[str] = Field(None, max_length=16)


class RehearsalResponse(BaseModel):
    simulated_reply: str
    what_i_can_control: List[str]
    what_i_cannot_control: List[str]
    coach_feedback: Optional[str] = None
    exportable_phrases: List[str] = Field(default_factory=list)
    safety: Optional[SafetyClassification] = None
    provider_used: str = "deterministic_safe"
    inference_location: Literal["cloud", "on_device", "local_fallback"] = "local_fallback"
    fallback_used: bool = False
    help_now: Optional[HelpNowResponse] = None
