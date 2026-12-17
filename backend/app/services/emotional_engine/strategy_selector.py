"""Support strategy selection producing a structured internal response plan."""

from __future__ import annotations

from app.schemas.chat import CompanionMode, InternalStrategyPlan, SupportNeed


def select_strategy_plan(
    *,
    support_need: SupportNeed,
    emotional_intensity: int,
    is_uncertain: bool,
    requested_mode: CompanionMode,
    explicit_preferences: dict,
) -> InternalStrategyPlan:
    """Produce a disciplined internal response structure instead of generic pep talks."""
    wants_presence_only = bool(explicit_preferences.get("wants_presence_only"))
    wants_no_advice = bool(explicit_preferences.get("wants_no_advice"))

    if wants_presence_only:
        return InternalStrategyPlan(
            strategy_name="listen_and_validate",
            primary_goal="Offer quiet, unhurried presence in 1-2 gentle sentences without probing.",
            pacing="minimal",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=0,
            avoid=["motivational speeches", "advice lists", "rapid questioning", "clinical labels"],
        )

    if is_uncertain and emotional_intensity <= 3 and support_need in ("listening", "reflection"):
        return InternalStrategyPlan(
            strategy_name="gentle_clarifying_check",
            primary_goal="Acknowledge ambiguity gently without assuming emotions as facts; ask one low-pressure check.",
            pacing="unhurried",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            avoid=["assuming feelings as facts", "motivational speeches", "unsolicited advice", "clinical labels"],
        )

    if support_need == "grounding":
        return InternalStrategyPlan(
            strategy_name="body_first_grounding",
            primary_goal="Offer one concrete sensory or breathing anchor before exploring thoughts.",
            pacing="minimal" if emotional_intensity >= 4 else "gentle",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=0 if emotional_intensity >= 4 else 1,
            avoid=["motivational speeches", "long explanations", "interrogation", "clinical labels"],
        )

    if support_need == "listening" or wants_no_advice:
        return InternalStrategyPlan(
            strategy_name="listen_and_validate",
            primary_goal="Reflect and validate the weight of what was shared without fixing or lecturing.",
            pacing="unhurried",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            avoid=["unsolicited advice", "motivational speeches", "silver-lining platitudes", "clinical labels"],
        )

    if support_need == "reflection":
        return InternalStrategyPlan(
            strategy_name="mirror_and_reflect_one_question",
            primary_goal="Mirror the user's phrasing tentatively and ask at most one clarifying question.",
            pacing="gentle",
            allow_advice=False,
            allow_motivational_framing=False,
            max_questions=1,
            avoid=["rushing to solutions", "motivational speeches", "certainty claims about feelings", "clinical labels"],
        )

    if support_need == "rehearsal":
        return InternalStrategyPlan(
            strategy_name="structured_rehearsal",
            primary_goal="Support safe communication practice with clear simulation boundaries.",
            pacing="steady",
            allow_advice=True,
            allow_motivational_framing=False,
            max_questions=1,
            avoid=["deceptive impersonation", "shaming", "clinical labels"],
        )

    allow_push = requested_mode in ("coach", "rage", "angry") and emotional_intensity <= 3
    return InternalStrategyPlan(
        strategy_name="one_small_concrete_step",
        primary_goal="Co-identify one tiny, doable next action rather than overwhelming with a 10-step list.",
        pacing="direct" if requested_mode in ("straight", "rage", "angry") else "steady",
        allow_advice=True,
        allow_motivational_framing=allow_push,
        max_questions=1,
        avoid=["20-step checklists", "coercive language", "empty hype", "clinical labels"],
    )
