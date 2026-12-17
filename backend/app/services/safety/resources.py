"""Independent LLM-free regional crisis resources & grounding flow (Layer 4)."""

from __future__ import annotations

from app.core.config import Settings, settings as default_settings
from app.schemas.chat import CrisisResource, HelpNowResponse

MEDICAL_SCREEN_NOTE = (
    "Note: Because you mentioned physical symptoms, please consider getting checked by a medical "
    "professional or calling emergency services (112) if symptoms are severe or sudden—physical causes should always be ruled out first."
)


def build_help_now_response(
    region: str | None = None,
    *,
    cfg: Settings | None = None,
) -> HelpNowResponse:
    """Build deterministic Help Now grounding + regional crisis resources (zero LLM)."""
    active_cfg = cfg or default_settings
    target_region = (region or active_cfg.CRISIS_REGION or "IN").upper()
    raw_list = active_cfg.CRISIS_RESOURCES.get(target_region) or active_cfg.CRISIS_RESOURCES.get("GLOBAL") or []
    resources = [CrisisResource(**entry) for entry in raw_list]
    return HelpNowResponse(
        region=target_region,
        title="You do not have to carry this alone.",
        grounding_steps=[
            "Slow down one breath: breathe in gently for 4 seconds, and exhale for 6 seconds.",
            "Feel both feet on the floor or your back against the chair.",
            "Name three steady things you can see around you right now.",
            "Reach out to one trusted person nearby or contact one of the verified human helplines below.",
        ],
        resources=resources,
        requires_llm=False,
    )


def format_crisis_bridge_text(region: str | None = None, *, cfg: Settings | None = None) -> str:
    """Format verified regional crisis contacts as plain text."""
    help_now = build_help_now_response(region=region, cfg=cfg)
    lines = [
        "You don't have to carry this alone. Please connect with a trusted person or verified human support right now:"
    ]
    for item in help_now.resources:
        lines.append(f"- {item.name}: {item.contact} ({item.availability})")
    return "\n".join(lines)
