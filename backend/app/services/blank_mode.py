"""Blank Mode ("I Am Blank" Toolkit) — low-cognitive-load guided expression."""

from __future__ import annotations

from app.core.config import Settings, settings as default_settings
from app.schemas.chat import (
    BlankModeOption,
    BlankModeRequest,
    BlankModeResponse,
)
from app.services.providers.base import BaseLLMProvider, ProviderError
from app.services.providers.factory import create_provider
from app.services.rag_pipeline import RAGPipeline, get_rag_pipeline
from app.services.safety import (
    build_help_now_response,
    run_deterministic_safety_rules,
    validate_output_safety,
)

_STARTER_OPTIONS = [
    BlankModeOption(
        id="overwhelmed_no_advice",
        label="Too much at once",
        text="I'm not sure how to explain this, but I've been overwhelmed and I don't need advice yet.",
    ),
    BlankModeOption(
        id="brain_empty",
        label="My mind feels blank",
        text="My brain feels empty right now. Can you stay with me and keep things simple?",
    ),
    BlankModeOption(
        id="body_heavy",
        label="Body feels tense",
        text="My body feels tight or restless, and I need a 30-second grounding pause first.",
    ),
    BlankModeOption(
        id="hard_conversation",
        label="Need words for someone",
        text="I need help finding short, honest words to tell someone I need space right now.",
    ),
]

_TONE_TEMPLATES = {
    "short": "I don't have many words right now, just wanted you to know I'm having a heavy moment.",
    "honest": "I'm feeling really stretched thin and my mind is blank—I'm trying to be honest without forcing a long explanation.",
    "boundary": "I care about us, and right now I need a little quiet space before we talk this through.",
    "formal": "I'm currently dealing with a lot and would appreciate a bit of extra time to respond thoughtfully.",
    "affectionate": "I'm feeling a bit overwhelmed and quiet today, thank you for being patient with me.",
}


def get_blank_mode_starter(region: str | None = None) -> BlankModeResponse:
    """Return immediate low-input Blank Mode prompt deck (zero LLM required)."""
    from app.schemas.chat import SafetyClassification

    return BlankModeResponse(
        tool="one_question",
        prompt="You don't have to explain everything. What feels closest right now?",
        options=_STARTER_OPTIONS,
        grounding_cue="Drop your shoulders and take one unhurried exhale.",
        stay_active=False,
        safety=SafetyClassification(level="low"),
        provider_used="deterministic_safe",
        inference_location="local_fallback",
        fallback_used=False,
    )


async def handle_blank_mode(
    request: BlankModeRequest,
    *,
    cfg: Settings | None = None,
    provider_override: BaseLLMProvider | None = None,
) -> BlankModeResponse:
    """Handle Blank Mode tools with safety checks and zero-LLM deterministic support."""
    active_cfg = cfg or default_settings
    text_to_check = request.fragment or ""
    safety = run_deterministic_safety_rules(text_to_check)
    help_now = build_help_now_response(region=request.region, cfg=active_cfg) if safety.show_crisis_bridge else None

    if safety.level == "urgent":
        return BlankModeResponse(
            tool="body_first",
            prompt="You don't have to find the right words right now. Your safety comes first.",
            options=[],
            grounding_cue="Take one slow breath and reach out to someone you trust or a helpline below.",
            stay_active=True,
            safety=safety,
            help_now=help_now,
            provider_used="deterministic_safe",
            inference_location="local_fallback",
            fallback_used=True,
        )

    if request.stay_with_me or request.tool == "stay_with_me":
        return BlankModeResponse(
            tool="stay_with_me",
            prompt="I'm here. No need to type anything until you want to.",
            options=[],
            grounding_cue="Notice one steady thing you can touch or see right now.",
            stay_active=True,
            safety=safety,
            help_now=help_now,
            provider_used="deterministic_safe",
            inference_location="local_fallback",
            fallback_used=False,
        )

    if request.tool == "body_first":
        return BlankModeResponse(
            tool="body_first",
            prompt="Let's start with your body for 30 seconds before using words.",
            options=[
                BlankModeOption(id="feet", label="Feet on floor", text="Press both feet gently into the floor."),
                BlankModeOption(id="exhale", label="Longer exhale", text="Breathe in for 4, out for 6, twice."),
                BlankModeOption(id="ready", label="Ready for 1 question", text="Okay, ask me one small question."),
            ],
            grounding_cue="Unclench your jaw and let your hands rest open.",
            stay_active=False,
            safety=safety,
            help_now=help_now,
            provider_used="deterministic_safe",
            inference_location="local_fallback",
            fallback_used=False,
        )

    if request.tool == "give_options":
        options = [
            BlankModeOption(id=tone, label=tone.title(), text=draft)
            for tone, draft in _TONE_TEMPLATES.items()
        ]
        return BlankModeResponse(
            tool="give_options",
            prompt="Pick whichever phrasing feels easiest—or edit it to fit you.",
            options=options,
            safety=safety,
            help_now=help_now,
            provider_used="deterministic_safe",
            inference_location="local_fallback",
            fallback_used=False,
        )

    if request.tool == "say_it_for_me":
        draft = _TONE_TEMPLATES[request.tone_preference]
        if request.fragment:
            provider: BaseLLMProvider | None = provider_override
            if provider is None and request.provider is not None:
                try:
                    provider = create_provider(request.provider, settings_obj=active_cfg)
                except ProviderError:
                    provider = None
            if provider is not None and provider.is_configured:
                try:
                    pipeline = RAGPipeline(cfg=active_cfg) if cfg is not None else get_rag_pipeline()
                    rag_ctx = await pipeline.retrieve_context(
                        query=f"expressing_needs communication | {request.tone_preference}",
                        safety=safety,
                        category="communication",
                    )
                    sys_prompt = (
                        "Turn the user's brief fragment into ONE gentle, low-pressure first-person sentence "
                        f"in a {request.tone_preference} tone. Do not diagnose or lecture."
                    )
                    if rag_ctx.context_text:
                        sys_prompt = f"{sys_prompt}\n\n{rag_ctx.context_text}"
                    resp = await provider.generate(
                        system_prompt=sys_prompt,
                        messages=[],
                        user_message=request.fragment,
                        max_tokens=120,
                    )
                    safe_text, is_safe, _ = validate_output_safety(
                        resp.text, safety, region=request.region, cfg=active_cfg
                    )
                    if is_safe:
                        return BlankModeResponse(
                            tool="say_it_for_me",
                            prompt=safe_text,
                            options=[BlankModeOption(id="draft", label="Suggested phrasing", text=safe_text)],
                            safety=safety,
                            help_now=help_now,
                            provider_used=resp.provider,
                            inference_location=resp.inference_location,
                            fallback_used=False,
                        )
                except ProviderError:
                    pass
        return BlankModeResponse(
            tool="say_it_for_me",
            prompt=draft,
            options=[BlankModeOption(id="draft", label="Suggested phrasing", text=draft)],
            safety=safety,
            help_now=help_now,
            provider_used="deterministic_safe",
            inference_location="local_fallback",
            fallback_used=bool(request.provider and request.fragment),
        )

    return BlankModeResponse(
        tool="one_question",
        prompt="Right now, does it feel more like your mind is heavy, noisy, or empty?",
        options=_STARTER_OPTIONS,
        grounding_cue="One word is enough.",
        safety=safety,
        help_now=help_now,
        provider_used="deterministic_safe",
        inference_location="local_fallback",
        fallback_used=False,
    )
