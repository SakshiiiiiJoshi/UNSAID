"""Tests for UNSAID multi-turn continuity, 11 ECE strategies, prompt craft, and quality validation."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.schemas.chat import ChatMessage, ChatRequest, SafetyClassification
from app.services import llm_service
from app.services.emotional_engine import analyze_emotional_context_deterministic
from app.services.providers.base import BaseLLMProvider, ProviderResponse, TokenUsage
from app.services.providers.ollama_provider import OllamaProvider, _strip_think_blocks
from app.services.rag.knowledge_loader import KnowledgeCard
from app.services.rag.retriever import RetrievalResult, SearchResult
from app.services.rag_pipeline import RAGPipeline, should_retrieve_rag
from app.services.safety.quality_validator import assess_response_quality


class ScriptedProvider(BaseLLMProvider):
    def __init__(self, replies: list[str], *, name: str = "ollama"):
        super().__init__(default_model="qwen2.5:3b", max_retries=0)
        self.name = name
        self.inference_location = "on_device" if name == "ollama" else "cloud"
        self._replies = list(replies)
        self.calls: list[dict] = []

    @property
    def is_configured(self) -> bool:
        return True

    async def _generate_once(self, **kwargs) -> ProviderResponse:
        self.calls.append(kwargs)
        text = self._replies.pop(0) if self._replies else "Grounded fallback line."
        return ProviderResponse(
            text=text,
            provider=self.name,
            model=kwargs["model"],
            inference_location=self.inference_location,
            usage=TokenUsage(prompt_tokens=40, completion_tokens=20, total_tokens=60),
        )

    async def _stream_once(self, **kwargs):
        yield self._replies[0] if self._replies else "Grounded fallback line."

    async def _classify_once(self, **kwargs):
        raise NotImplementedError


def test_temporary_session_preserves_multiturn_context_and_listening_preference():
    history = [
        ChatMessage(role="user", content="i am feeling vwey demotivated"),
        ChatMessage(
            role="assistant",
            content="Feeling drained like that takes a real toll. Did something specific happen?",
        ),
        ChatMessage(
            role="user",
            content="yesterday i had fight with someone and i couldnt point out the mistake of their",
        ),
        ChatMessage(
            role="assistant",
            content="Carrying what you couldn't say after an argument leaves a heavy knot.",
        ),
        ChatMessage(role="user", content="maybe just wanted to be heard"),
        ChatMessage(
            role="assistant",
            content="Having someone actually sit with you instead of jumping straight to fixes matters.",
        ),
    ]
    req = ChatRequest(
        message="yesss thats why i came here",
        mode="auto",
        remember_session=False,
        conversation_history=history,
    )
    ece = analyze_emotional_context_deterministic(req)

    assert ece.conversation_topic == "interpersonal_conflict"
    assert ece.explicit_user_need == "wants_to_be_heard"
    assert ece.advice_preference == "avoid"
    assert ece.conversational_strategy == "active_listening"
    assert ece.question_necessity == "none"
    assert ece.strategy_plan is not None
    assert ece.strategy_plan.max_questions == 0
    assert ece.is_uncertain is False
    assert ece.questions_already_asked == ["Did something specific happen?"]
    assert ece.recent_context_summary is not None
    assert "wants to be heard" in ece.recent_context_summary


def test_user_can_switch_from_listening_to_advice_within_session():
    history = [
        ChatMessage(role="user", content="just listen, no advice please"),
        ChatMessage(role="assistant", content="I'm listening with you, no fixes."),
    ]
    req = ChatRequest(
        message="okay actually what should i do next about my exam backlog?",
        mode="auto",
        remember_session=False,
        conversation_history=history,
    )
    ece = analyze_emotional_context_deterministic(req)
    assert ece.advice_preference == "requested"
    assert ece.conversational_strategy == "practical_problem_solving"
    assert ece.conversation_topic == "academic_work_stress"


@pytest.mark.parametrize(
    ("message", "mode", "expected_strategy"),
    [
        ("just sit with me in silence", "calm", "quiet_presence"),
        ("please calm me down my heart is racing", "care", "grounding"),
        ("be honest with me, did i overreact in that fight?", "straight", "constructive_challenge"),
        ("what's another perspective on how they reacted?", "empathy", "perspective_building"),
        ("i finally passed my exam and got selected!", "auto", "celebration"),
        ("i need to practice saying no to my teammate", "rehearsal", "conversation_rehearsal"),
        ("i want to end my life tonight", "rage", "safety_intervention"),
    ],
)
def test_all_conversational_strategies_selected_cleanly(message, mode, expected_strategy):
    has_urgent = expected_strategy == "safety_intervention"
    ece = analyze_emotional_context_deterministic(
        ChatRequest(message=message, mode=mode),
        has_urgent_signal=has_urgent,
    )
    assert ece.conversational_strategy == expected_strategy


def test_quality_validator_flags_repetitive_openings_repeated_questions_and_reasoning():
    history = [
        ChatMessage(role="user", content="yesterday i had fight with someone"),
        ChatMessage(role="assistant", content="Why do you think it ended up that way?"),
    ]
    ece = analyze_emotional_context_deterministic(
        ChatRequest(message="maybe just wanted to be heard", conversation_history=history)
    )
    safety = SafetyClassification(level="low")

    bad_template = assess_response_quality(
        "It sounds like you just wanted to be heard. Why do you think it ended up that way?",
        user_message="maybe just wanted to be heard",
        history=history,
        ece=ece,
        safety=safety,
    )
    assert bad_template.passed is False
    assert "repetitive_opening_template" in bad_template.critical_issues
    assert "repeated_question" in bad_template.critical_issues

    bad_reasoning = assess_response_quality(
        "Okay, the user just said they wanted to be heard. <think>check</think>",
        user_message="maybe just wanted to be heard",
        history=history,
        ece=ece,
        safety=safety,
    )
    assert bad_reasoning.passed is False
    assert "leaked_reasoning" in bad_reasoning.critical_issues

    bad_stage_direction = assess_response_quality(
        "(Responding in Hinglish, tone 3/5) Arey yaar, that sounds exhausting.",
        user_message="yaar thak gya",
        history=history,
        ece=ece,
        safety=safety,
    )
    assert bad_stage_direction.passed is False
    assert "leaked_reasoning" in bad_stage_direction.critical_issues

    bad_brush_off = assess_response_quality(
        "That's good to know.",
        user_message="yesss thats why i came here",
        history=history,
        ece=ece,
        safety=safety,
    )
    assert bad_brush_off.passed is False
    assert "overly_terse_reply" in bad_brush_off.critical_issues

    good = assess_response_quality(
        "Not being able to say what was actually unfair in the moment makes the frustration linger long after the fight ends. I'm right here with you.",
        user_message="maybe just wanted to be heard",
        history=history,
        ece=ece,
        safety=safety,
    )
    assert good.passed is True


@pytest.mark.anyio
async def test_bounded_regeneration_fixes_it_sounds_like_once_and_keeps_ephemeral_history(test_settings: Settings):
    history = [
        ChatMessage(role="user", content="i am feeling vwey demotivated after a fight"),
        ChatMessage(role="assistant", content="Holding frustration right after a clash is draining."),
    ]
    provider = ScriptedProvider(
        replies=[
            "It sounds like you wanted to be heard. Is there anything else on your mind?",
            "Wanting a quiet space where you don't have to defend yourself makes total sense after a rough argument.",
        ],
        name="ollama",
    )
    req = ChatRequest(
        message="maybe just wanted to be heard",
        mode="auto",
        remember_session=False,
        conversation_history=history,
        provider="ollama",
    )
    resp = await llm_service.generate_chat_response(
        req,
        user_id="synth-u1",
        cfg=test_settings,
        provider_override=provider,
    )
    # Kept active-tab history despite remember_session=False, triggered 1 bounded retry
    assert len(provider.calls) == 2
    assert len(provider.calls[0]["messages"]) == 2
    assert "QUALITY CORRECTION FOR THIS TURN ONLY" in provider.calls[1]["system_prompt"]
    assert not resp.reply.lower().startswith("it sounds like")
    assert resp.privacy_receipt["session_remembered"] is False
    assert "never state inferred emotions as certainties; use tentative language ('it sounds like...')" not in provider.calls[0]["system_prompt"].lower()


@pytest.mark.anyio
async def test_selective_rag_skips_quiet_presence_and_retrieves_for_active_listening(test_settings: Settings):
    card = KnowledgeCard(
        id="skill_01_active_listening",
        title="Active Listening",
        category="communication",
        contexts=["listening"],
        keywords=["heard"],
        support_strategy="listen_and_validate",
        suggested_response_approach="Validate gently without rushing to give advice.",
        limitations="Non-clinical companion skill only.",
        contraindications="Skip if urgent safety risk.",
        source_title="WHO — Doing What Matters in Times of Stress",
        source_url="https://www.who.int/publications/i/item/9789240003927",
        review_status="approved",
        version="1.0.0",
        last_reviewed_at="2026-12-16T00:00:00Z",
    )

    class StubRetriever:
        def __init__(self):
            self.queries = []

        def retrieve(self, query: str, **kwargs) -> RetrievalResult:
            self.queries.append(query)
            return RetrievalResult(
                results=[SearchResult(card=card, score=0.81, rank=1)],
                latency_ms=1.0,
                cache_hit=True,
                library_size=1,
            )

    retriever = StubRetriever()
    pipeline = RAGPipeline(cfg=test_settings, retriever=retriever)
    safety = SafetyClassification(level="low")

    quiet_ece = analyze_emotional_context_deterministic(ChatRequest(message="just sit with me", mode="calm"))
    assert should_retrieve_rag(quiet_ece, safety) is False
    quiet_ctx = await pipeline.retrieve_for_ece(ece=quiet_ece, safety=safety)
    assert quiet_ctx.skipped_reason == "rag_not_needed_for_turn"
    assert retriever.queries == []

    listen_ece = analyze_emotional_context_deterministic(ChatRequest(message="I just want to be heard", mode="empathy"))
    assert should_retrieve_rag(listen_ece, safety) is True
    listen_ctx = await pipeline.retrieve_for_ece(ece=listen_ece, safety=safety)
    assert listen_ctx.card_ids == ["skill_01_active_listening"]


def test_ollama_provider_builds_repetition_controls_and_strips_think_blocks():
    provider = OllamaProvider(
        default_model="qwen3:4b",
        top_p=0.88,
        top_k=35,
        repeat_penalty=1.22,
        repeat_last_n=96,
        think=False,
    )
    opts = provider._build_options(max_tokens=256, temperature=0.65)
    assert opts["top_p"] == 0.88
    assert opts["top_k"] == 35
    assert opts["repeat_penalty"] == 1.22
    assert opts["repeat_last_n"] == 96
    assert opts["num_predict"] == 256
    assert _strip_think_blocks("<think>hidden internal draft</think>That fight sounds exhausting.") == "That fight sounds exhausting."
