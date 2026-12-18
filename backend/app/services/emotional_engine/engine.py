"""Emotional Context Engine (ECE) orchestrator."""

from __future__ import annotations

from typing import Callable

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.chat import ChatMessage, ChatRequest, EmotionalContext, StructuredECERefinement
from app.services.emotional_engine.context_analyzer import analyze_context_uncertainty
from app.services.emotional_engine.emotion_classifier import classify_emotion_signals
from app.services.emotional_engine.intent_classifier import classify_intent_and_preferences
from app.services.emotional_engine.strategy_selector import select_strategy_plan
from app.services.providers.base import BaseLLMProvider, ProviderError, TokenUsage

logger = get_logger(__name__)

ECE_REFINER_PROMPT = (
    "You extract tentative, non-diagnostic conversational context from one user turn. "
    "Return JSON only matching keys: "
    '{"possible_signals": ["..."], "conversational_intent": '
    '"venting|reflection|grounding|practical_guidance|rehearsal|presence_only|celebration|unclear", '
    '"support_need": "listening|reflection|grounding|practical_guidance|rehearsal", '
    '"emotional_intensity": 1..5, "uncertainty": 0.0..1.0}. '
    "Never diagnose conditions or quote user text."
)


class EmotionalContextEngine:
    """Modular ECE pipeline combining emotion, intent, session continuity, uncertainty, and strategy."""

    @staticmethod
    def analyze_deterministic(
        request: ChatRequest,
        *,
        history: list[ChatMessage] | None = None,
        has_urgent_signal: bool = False,
    ) -> EmotionalContext:
        active_history = history if history is not None else request.conversation_history
        emotion = classify_emotion_signals(request.message, history=active_history)
        intent = classify_intent_and_preferences(request, emotion.possible_signals, history=active_history)
        ctx = analyze_context_uncertainty(request, emotion.possible_signals, history=active_history)
        plan = select_strategy_plan(
            support_need=intent.support_need,
            emotional_intensity=emotion.emotional_intensity,
            is_uncertain=ctx.is_uncertain,
            requested_mode=request.mode,
            explicit_preferences=intent.explicit_preferences,
            advice_preference=intent.advice_preference,
            has_urgent_signal=has_urgent_signal,
        )
        return EmotionalContext(
            possible_signals=emotion.possible_signals,
            conversational_intent=intent.conversational_intent,
            emotional_intensity=emotion.emotional_intensity,
            support_need=intent.support_need,
            support_strategy=plan.strategy_name,
            conversational_strategy=plan.conversational_strategy,
            strategy_plan=plan,
            conversation_topic=emotion.conversation_topic,
            explicit_user_need=intent.explicit_user_need,
            advice_preference=plan.advice_preference,
            question_necessity=plan.question_necessity,
            recent_context_summary=intent.recent_context_summary,
            questions_already_asked=intent.questions_already_asked,
            uncertainty=ctx.uncertainty,
            is_uncertain=ctx.is_uncertain,
            uncertainty_reason=ctx.uncertainty_reason,
            language_detected=emotion.language_detected,
            explicit_preferences=intent.explicit_preferences,
        )

    @classmethod
    async def analyze(
        cls,
        request: ChatRequest,
        *,
        provider: BaseLLMProvider | None,
        user_id: str,
        cfg: Settings,
        record_usage_cb: Callable[[str, str, TokenUsage], None] | None = None,
        has_urgent_signal: bool = False,
        history: list[ChatMessage] | None = None,
    ) -> EmotionalContext:
        ece = cls.analyze_deterministic(
            request,
            history=history,
            has_urgent_signal=has_urgent_signal,
        )
        if (
            has_urgent_signal
            or not ece.is_uncertain
            or not cfg.LLM_ENABLE_STRUCTURED_CLASSIFIER
            or provider is None
            or not provider.is_configured
        ):
            return ece

        try:
            refined, usage = await provider.classify_structured(
                system_prompt=ECE_REFINER_PROMPT,
                user_message=request.message[: cfg.LLM_MAX_INPUT_CHARS],
                schema_model=StructuredECERefinement,
                max_tokens=cfg.LLM_CLASSIFIER_MAX_OUTPUT_TOKENS,
            )
            if record_usage_cb is not None:
                record_usage_cb(user_id, provider.name, usage)
        except ProviderError as exc:
            logger.debug("Optional ECE refinement skipped (%s): %s", provider.name, type(exc).__name__)
            return ece

        final_need = request.explicit_support_need or refined.support_need
        final_uncertainty = round(min(1.0, max(ece.uncertainty * 0.5 + refined.uncertainty * 0.5, 0.0)), 2)
        final_is_uncertain = final_uncertainty >= 0.50
        plan = select_strategy_plan(
            support_need=final_need,
            emotional_intensity=refined.emotional_intensity,
            is_uncertain=final_is_uncertain,
            requested_mode=request.mode,
            explicit_preferences=ece.explicit_preferences,
            advice_preference=ece.advice_preference,
            has_urgent_signal=has_urgent_signal,
        )
        return ece.model_copy(
            update={
                "possible_signals": refined.possible_signals or ece.possible_signals,
                "conversational_intent": refined.conversational_intent,
                "support_need": final_need,
                "support_strategy": plan.strategy_name,
                "conversational_strategy": plan.conversational_strategy,
                "strategy_plan": plan,
                "emotional_intensity": refined.emotional_intensity,
                "advice_preference": plan.advice_preference,
                "question_necessity": plan.question_necessity,
                "uncertainty": final_uncertainty,
                "is_uncertain": final_is_uncertain,
            }
        )


def analyze_emotional_context_deterministic(
    request: ChatRequest,
    *,
    history: list[ChatMessage] | None = None,
    has_urgent_signal: bool = False,
) -> EmotionalContext:
    return EmotionalContextEngine.analyze_deterministic(
        request,
        history=history,
        has_urgent_signal=has_urgent_signal,
    )


async def analyze_emotional_context(
    request: ChatRequest,
    *,
    provider: BaseLLMProvider | None,
    user_id: str,
    cfg: Settings,
    record_usage_cb: Callable[[str, str, TokenUsage], None] | None = None,
    has_urgent_signal: bool = False,
    history: list[ChatMessage] | None = None,
) -> EmotionalContext:
    return await EmotionalContextEngine.analyze(
        request,
        provider=provider,
        user_id=user_id,
        cfg=cfg,
        record_usage_cb=record_usage_cb,
        has_urgent_signal=has_urgent_signal,
        history=history,
    )
