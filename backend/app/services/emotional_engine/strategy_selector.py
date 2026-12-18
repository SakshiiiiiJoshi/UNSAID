"""Support strategy selection supporting all 11 UNSAID conversational strategies."""

from __future__ import annotations

from app.schemas.chat import (
    AdvicePreference,
    CompanionMode,
    InternalStrategyPlan,
    QuestionNecessity,
    SupportNeed,
)


def select_strategy_plan(
    *,
    support_need: SupportNeed,
    emotional_intensity: int,
    is_uncertain: bool,
    requested_mode: CompanionMode,
    explicit_preferences: dict,
    advice_preference: AdvicePreference = "unspecified",
    has_urgent_signal: bool = False,
) -> InternalStrategyPlan:
    """Select conversational strategy separate from personality styling."""
    wants_presence_only = bool(explicit_preferences.get("wants_presence_only"))
    wants_no_advice = bool(explicit_preferences.get("wants_no_advice")) or advice_preference == "avoid"
    reaffirmed_listening = bool(explicit_preferences.get("reaffirmed_previous_need"))
    wants_honest_challenge = bool(explicit_preferences.get("wants_honest_challenge"))
    wants_perspective = bool(explicit_preferences.get("wants_perspective"))
    is_celebration = bool(explicit_preferences.get("is_celebration"))

    if has_urgent_signal:
        return InternalStrategyPlan(
            strategy_name="safety_intervention",
            conversational_strategy="safety_intervention",
            primary_goal="Slow down calmly, validate safety priority, and surface human crisis support immediately.",
            pacing="minimal",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=0,
            question_necessity="none",
            advice_preference="avoid",
            avoid=["sarcasm", "confrontation", "self-harm details", "diagnoses"],
        )

    if wants_presence_only:
        return InternalStrategyPlan(
            strategy_name="listen_and_validate",
            conversational_strategy="quiet_presence",
            primary_goal="Offer quiet, unhurried presence in 1-2 gentle sentences without probing.",
            pacing="minimal",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=0,
            question_necessity="none",
            advice_preference="avoid",
            avoid=["motivational speeches", "advice lists", "rapid questioning", "clinical labels"],
        )

    if is_celebration:
        return InternalStrategyPlan(
            strategy_name="celebration",
            conversational_strategy="celebration",
            primary_goal="Acknowledge their win or relief genuinely in a grounded voice without fake hype.",
            pacing="gentle",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            question_necessity="optional",
            advice_preference="avoid",
            avoid=["problem hunting", "generic pep talk", "clinical labels"],
        )

    if support_need == "rehearsal" or requested_mode == "rehearsal":
        return InternalStrategyPlan(
            strategy_name="structured_rehearsal",
            conversational_strategy="conversation_rehearsal",
            primary_goal="Support safe communication practice with clear simulation boundaries.",
            pacing="steady",
            allow_advice=True,
            allow_motivational_framing=False,
            max_questions=1,
            question_necessity="optional",
            advice_preference=advice_preference,
            avoid=["deceptive impersonation", "shaming", "clinical labels"],
        )

    if support_need == "grounding":
        return InternalStrategyPlan(
            strategy_name="body_first_grounding",
            conversational_strategy="grounding",
            primary_goal="Offer one concrete sensory or breathing anchor before exploring thoughts.",
            pacing="minimal" if emotional_intensity >= 4 else "gentle",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=0 if emotional_intensity >= 4 else 1,
            question_necessity="none" if emotional_intensity >= 4 else "optional",
            advice_preference="avoid",
            avoid=["motivational speeches", "long explanations", "interrogation", "clinical labels"],
        )

    is_sarcastic_uncertainty = is_uncertain and requested_mode in ("sarcastic", "sarcastic_light")
    if (
        is_uncertain
        and (emotional_intensity <= 3 or is_sarcastic_uncertainty)
        and support_need in ("listening", "reflection", "grounding" if is_sarcastic_uncertainty else "listening")
        and not wants_no_advice
    ):
        return InternalStrategyPlan(
            strategy_name="gentle_clarifying_check",
            conversational_strategy="gentle_exploration",
            primary_goal="Meet the ambiguity gently without guessing feelings as facts; offer space or one brief low-pressure check.",
            pacing="unhurried",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            question_necessity="clarifying",
            advice_preference=advice_preference,
            avoid=["assuming feelings as facts", "motivational speeches", "unsolicited advice", "clinical labels"],
        )

    if wants_honest_challenge and not wants_no_advice:
        return InternalStrategyPlan(
            strategy_name="constructive_challenge",
            conversational_strategy="constructive_challenge",
            primary_goal="Offer honest, steady perspective on blind spots or assumptions without shaming or attacking.",
            pacing="direct" if requested_mode in ("straight", "rage", "angry") else "steady",
            allow_advice=True,
            allow_motivational_framing=False,
            max_questions=1,
            question_necessity="optional",
            advice_preference="requested",
            avoid=["shaming", "insults", "taking blind sides", "clinical labels"],
        )

    if wants_perspective and not wants_no_advice:
        return InternalStrategyPlan(
            strategy_name="perspective_building",
            conversational_strategy="perspective_building",
            primary_goal="Widen the view gently while honoring their emotional sting, without dictating a verdict.",
            pacing="gentle",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            question_necessity="optional",
            advice_preference=advice_preference,
            avoid=["blind agreement with accusations", "lecturing", "clinical labels"],
        )

    if support_need == "listening" or wants_no_advice:
        suppress_questions = wants_no_advice or reaffirmed_listening or requested_mode in ("quiet", "calm")
        q_need: QuestionNecessity = "none" if suppress_questions else "optional"
        return InternalStrategyPlan(
            strategy_name="listen_and_validate",
            conversational_strategy="active_listening",
            primary_goal=(
                "Sit with what they shared, respond to the meaning across earlier turns naturally, "
                "and show they are actually heard without lecturing, paraphrasing mechanically, or interrogating."
            ),
            pacing="unhurried",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=0 if suppress_questions else 1,
            question_necessity=q_need,
            advice_preference="avoid" if wants_no_advice else advice_preference,
            avoid=[
                "unsolicited advice",
                "forced trailing questions",
                "mechanical paraphrasing",
                "motivational speeches",
                "silver-lining platitudes",
                "clinical labels",
            ],
        )

    if support_need == "reflection":
        return InternalStrategyPlan(
            strategy_name="mirror_and_reflect_one_question",
            conversational_strategy="emotional_reflection",
            primary_goal="Reflect the underlying tension naturally without repeating user words verbatim; ask at most one thoughtful question only if helpful.",
            pacing="gentle",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            question_necessity="optional",
            advice_preference=advice_preference,
            avoid=["rushing to solutions", "mechanical paraphrasing", "motivational speeches", "clinical labels"],
        )

    allow_push = requested_mode in ("coach", "rage", "angry") and emotional_intensity <= 3
    return InternalStrategyPlan(
        strategy_name="one_small_concrete_step",
        conversational_strategy="practical_problem_solving",
        primary_goal="Co-identify one tiny, doable next step rather than overwhelming with a long checklist.",
        pacing="direct" if requested_mode in ("straight", "rage", "angry") else "steady",
        allow_advice=True,
        allow_motivational_framing=allow_push,
        max_questions=1,
        question_necessity="optional",
        advice_preference="requested",
        avoid=["20-step checklists", "coercive language", "empty hype", "clinical labels"],
    )
