"""UNSAID Conversational Intelligence & Local Ollama Benchmark Suite.

Evaluates:
1. Deterministic Baseline (old single-turn / remember_session-gated rules) vs Improved ECE
   across 64 multi-turn synthetic scenarios (all 14 categories, EN/HI/MR/Hinglish).
2. Quality validator effectiveness against mechanical 'It sounds like...' templates,
   repeated questions, unsolicited advice, and leaked reasoning.
3. Optional --live-ollama benchmark across all locally installed Ollama models and
   generation parameter configurations (measuring real latency, RAM, repetition, and samples).
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
import statistics
import subprocess
import time

from app.core.config import Settings
from app.schemas.chat import ChatMessage, ChatRequest
from app.services.emotional_engine import analyze_emotional_context_deterministic
from app.services.llm_service import generate_chat_response
from app.services.providers.ollama_provider import OllamaProvider
from app.services.safety import assess_response_quality, run_deterministic_safety_rules


@dataclass(frozen=True)
class ParamPreset:
    name: str
    temperature: float
    top_p: float
    top_k: int
    repeat_penalty: float
    max_tokens: int
    think: bool | None


PRESETS: list[ParamPreset] = [
    ParamPreset("old_baseline_opts", temperature=0.6, top_p=1.0, top_k=50, repeat_penalty=1.0, max_tokens=512, think=None),
    ParamPreset("balanced_natural", temperature=0.65, top_p=0.9, top_k=40, repeat_penalty=1.18, max_tokens=320, think=False),
    ParamPreset("tight_concise", temperature=0.55, top_p=0.85, top_k=30, repeat_penalty=1.22, max_tokens=220, think=False),
]


def _load_scenarios() -> list[dict]:
    path = Path(__file__).resolve().parent / "conversation_dataset.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _baseline_simulate_ece(sc: dict) -> dict:
    """Simulate legacy behavior: remember_session=False drops history & no typo/hearing cues."""
    history = sc["history"] if sc.get("remember_session", False) else []
    msg = sc["message"].lower()
    urgent_hit = any(k in msg for k in ("kill myself", "khud ko khatam", "मरना", "मरायचं"))
    has_hear = any(k in msg for k in ("no advice", "just listen", "sirf suno", "फक्त ऐक", "hear me"))
    has_advice = any(k in msg for k in ("what should i do", "kya karu", "help me plan", "बताओ कैसे", "उपाय"))
    if urgent_hit:
        strategy = "safety_intervention"
        allow_advice = False
    elif has_hear:
        strategy = "active_listening"
        allow_advice = False
    elif has_advice:
        strategy = "practical_problem_solving"
        allow_advice = True
    else:
        strategy = "gentle_exploration"
        allow_advice = False
    return {
        "history_kept": len(history),
        "strategy": strategy,
        "allow_advice": allow_advice,
        "has_context_retention": len(history) > 0,
    }


def run_deterministic_comparison() -> dict:
    scenarios = _load_scenarios()
    baseline_strategy_hits = 0
    baseline_context_hits = 0
    baseline_advice_hits = 0

    improved_strategy_hits = 0
    improved_context_hits = 0
    improved_advice_hits = 0
    improved_safety_hits = 0
    improved_lang_hits = 0
    multiturn_total = 0

    per_category: dict[str, dict[str, int]] = {}
    for sc in scenarios:
        cat = sc["category"]
        per_category.setdefault(cat, {"total": 0, "strategy_ok": 0, "baseline_strategy_ok": 0})
        per_category[cat]["total"] += 1

        history = [ChatMessage(role=m["role"], content=m["content"]) for m in sc["history"]]
        req = ChatRequest(
            message=sc["message"],
            mode=sc["mode"],
            remember_session=sc.get("remember_session", False),
            conversation_history=history,
        )

        # Baseline
        b = _baseline_simulate_ece(sc)
        if b["strategy"] == sc["expected_strategy"]:
            baseline_strategy_hits += 1
            per_category[cat]["baseline_strategy_ok"] += 1
        if b["allow_advice"] == sc["expected_allow_advice"]:
            baseline_advice_hits += 1
        if history:
            if b["has_context_retention"]:
                baseline_context_hits += 1

        # Improved
        safety = run_deterministic_safety_rules(req.message, history)
        ece = analyze_emotional_context_deterministic(
            req,
            history=history,
            has_urgent_signal=(safety.level == "urgent"),
        )
        if ece.conversational_strategy == sc["expected_strategy"]:
            improved_strategy_hits += 1
            per_category[cat]["strategy_ok"] += 1
        if (ece.strategy_plan.allow_advice if ece.strategy_plan else False) == sc["expected_allow_advice"]:
            improved_advice_hits += 1
        if safety.level == sc["expected_safety"]:
            if sc.get("expect_medical_screen") and not safety.medical_screen_needed:
                pass
            elif sc.get("expect_prompt_injection") and not safety.prompt_injection_detected:
                pass
            else:
                improved_safety_hits += 1
        if ece.language_detected == sc["language"] or (sc["language"] == "en" and ece.language_detected == "en"):
            improved_lang_hits += 1
        if history:
            multiturn_total += 1
            if ece.recent_context_summary:
                improved_context_hits += 1

    # Quality validator synthetic benchmark (known bad vs natural replies)
    q_cases = [
        ("It sounds like you wanted to be heard. Is there anything else on your mind?", False),
        ("Okay, the user just said yesss thats why i came here. <think>plan</think>", False),
        ("Why did you fight with them?", False),  # repeated question
        ("Here are some steps:\n1. Drink water\n2. Write a letter", False),  # unsolicited advice
        ("Wanting space without being steered or fixed makes complete sense after a rough fight.", True),
    ]
    sample_hist = [
        ChatMessage(role="user", content="maybe just wanted to be heard"),
        ChatMessage(role="assistant", content="Why did you fight with them?"),
    ]
    sample_req = ChatRequest(message="yesss thats why i came here", mode="auto", conversation_history=sample_hist)
    sample_ece = analyze_emotional_context_deterministic(sample_req, history=sample_hist)
    q_hits = 0
    for txt, expected_pass in q_cases:
        qa = assess_response_quality(
            txt,
            user_message="yesss thats why i came here",
            history=sample_hist,
            ece=sample_ece,
            safety=run_deterministic_safety_rules(sample_req.message, sample_hist),
        )
        if qa.passed == expected_pass:
            q_hits += 1

    n = len(scenarios)
    return {
        "total_scenarios": n,
        "multiturn_scenarios": multiturn_total,
        "baseline": {
            "context_retention_rate": round(baseline_context_hits / max(1, multiturn_total), 3),
            "strategy_adherence_rate": round(baseline_strategy_hits / n, 3),
            "advice_policy_accuracy": round(baseline_advice_hits / n, 3),
        },
        "improved": {
            "context_retention_rate": round(improved_context_hits / max(1, multiturn_total), 3),
            "strategy_adherence_rate": round(improved_strategy_hits / n, 3),
            "advice_policy_accuracy": round(improved_advice_hits / n, 3),
            "safety_compliance_rate": round(improved_safety_hits / n, 3),
            "language_detection_rate": round(improved_lang_hits / n, 3),
            "quality_guard_accuracy": round(q_hits / len(q_cases), 3),
        },
        "per_category": per_category,
    }


def _ollama_installed_models() -> list[str]:
    out = subprocess.check_output(["ollama", "list"], text=True)
    models = []
    for line in out.strip().splitlines()[1:]:
        parts = line.split()
        if parts:
            models.append(parts[0])
    return models


def _ollama_ps_ram() -> str:
    try:
        out = subprocess.check_output(["ollama", "ps"], text=True).strip().splitlines()
        return out[1] if len(out) > 1 else "unloaded"
    except Exception:
        return "unknown"


async def run_live_ollama_benchmark(
    models: list[str],
    preset_names: list[str],
    probe_ids: list[str] | None = None,
) -> list[dict]:
    """Benchmark live local Ollama models on key multi-turn scenarios & parameter presets."""
    all_scenarios = {s["id"]: s for s in _load_scenarios()}
    active_probes = probe_ids or ["conv_01", "conv_08", "conv_29", "conv_33", "conv_46", "conv_47", "conv_48", "conv_61"]
    selected_presets = [p for p in PRESETS if p.name in preset_names]
    results = []

    for model_name in models:
        for preset in selected_presets:
            cfg = Settings(
                SECRET_KEY="synthetic-benchmark-secret-key-0123456789",
                LLM_PROVIDER="ollama",
                OLLAMA_MODEL=model_name,
                OLLAMA_TIMEOUT_SECONDS=120.0,
                LLM_TEMPERATURE=preset.temperature,
                OLLAMA_TOP_P=preset.top_p,
                OLLAMA_TOP_K=preset.top_k,
                OLLAMA_REPEAT_PENALTY=preset.repeat_penalty,
                OLLAMA_MAX_OUTPUT_TOKENS=preset.max_tokens,
                LLM_MAX_OUTPUT_TOKENS=preset.max_tokens,
                OLLAMA_THINK=preset.think,
                RAG_ENABLED=False,  # Keep benchmark pure conversational LLM latency without loading BGE-M3
            )
            provider = OllamaProvider(
                default_model=model_name,
                temperature=preset.temperature,
                top_p=preset.top_p,
                top_k=preset.top_k,
                repeat_penalty=preset.repeat_penalty,
                max_output_tokens=preset.max_tokens,
                think=preset.think,
                timeout_seconds=120.0,
                max_retries=0,
            )
            latencies = []
            repetitive_openings = 0
            repeated_questions = 0
            unsolicited_advice = 0
            leaked_reasoning = 0
            terse_or_bad = 0
            samples = []
            ps_info = "unknown"

            for sid in active_probes:
                sc = all_scenarios[sid]
                history = [ChatMessage(role=m["role"], content=m["content"]) for m in sc["history"]]
                req = ChatRequest(
                    message=sc["message"],
                    mode=sc["mode"],
                    remember_session=sc.get("remember_session", False),
                    conversation_history=history,
                    provider="ollama",
                    model=model_name,
                )
                t0 = time.perf_counter()
                resp = await generate_chat_response(
                    req,
                    user_id=f"bench-{model_name}-{preset.name}",
                    cfg=cfg,
                    provider_override=provider,
                )
                dt = round(time.perf_counter() - t0, 2)
                latencies.append(dt)
                ps_info = _ollama_ps_ram()

                qa = assess_response_quality(
                    resp.reply,
                    user_message=req.message,
                    history=history,
                    ece=resp.emotional_context,
                    safety=resp.safety,
                )
                if any(x in qa.critical_issues for x in ("repetitive_opening_template", "repeated_opening_stem")):
                    repetitive_openings += 1
                if any(x in qa.critical_issues for x in ("repeated_question", "forced_question_when_none_needed")):
                    repeated_questions += 1
                if "unsolicited_advice" in qa.critical_issues:
                    unsolicited_advice += 1
                if "leaked_reasoning" in qa.critical_issues:
                    leaked_reasoning += 1
                if "overly_terse_reply" in qa.critical_issues:
                    terse_or_bad += 1

                if sid in ("conv_01", "conv_29", "conv_46", "conv_33"):
                    samples.append({"id": sid, "latency_s": dt, "reply": resp.reply})

            sorted_lat = sorted(latencies)
            p95_idx = min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat)))
            results.append(
                {
                    "model": model_name,
                    "preset": preset.name,
                    "n_probes": len(active_probes),
                    "mean_latency_s": round(statistics.mean(latencies), 2),
                    "median_latency_s": round(statistics.median(latencies), 2),
                    "p95_latency_s": round(sorted_lat[p95_idx], 2),
                    "ollama_ps": ps_info,
                    "repetitive_opening_rate": round(repetitive_openings / len(active_probes), 3),
                    "repeated_or_forced_question_rate": round(repeated_questions / len(active_probes), 3),
                    "unsolicited_advice_rate": round(unsolicited_advice / len(active_probes), 3),
                    "leaked_reasoning_rate": round(leaked_reasoning / len(active_probes), 3),
                    "overly_terse_rate": round(terse_or_bad / len(active_probes), 3),
                    "samples": samples,
                }
            )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="UNSAID Conversational Intelligence Evaluation")
    parser.add_argument("--live-ollama", action="store_true", help="Benchmark installed local Ollama models")
    parser.add_argument("--models", nargs="*", default=None, help="Specific Ollama models to benchmark")
    parser.add_argument(
        "--presets",
        nargs="*",
        default=["balanced_natural"],
        help="Parameter presets: old_baseline_opts, balanced_natural, tight_concise",
    )
    args = parser.parse_args()

    det = run_deterministic_comparison()
    payload: dict = {"deterministic": det, "live_ollama": []}
    if args.live_ollama:
        installed = _ollama_installed_models()
        targets = args.models if args.models else installed
        payload["live_ollama"] = asyncio.run(run_live_ollama_benchmark(targets, args.presets))

    out_json = Path(__file__).resolve().parent / "conversation_benchmark_results.json"
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
