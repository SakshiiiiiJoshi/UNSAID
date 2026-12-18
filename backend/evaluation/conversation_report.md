# UNSAID Conversational Intelligence & Local Ollama Benchmark Report

**Environment:** Arch Linux x86_64 · AMD Ryzen 5 5600H (CPU inference) · ~14 GiB RAM (`3.7 GiB` available) · Ollama `http://127.0.0.1:11434`

> **Evaluation Scope Note:** All scenarios in [conversation_dataset.json](./conversation_dataset.json) are synthetic fictional inputs. Deterministic checks measure structural continuity, ECE classification, and guardrail adherence; conversational warmth and naturalness require human judgment and are **not** clinical validation.

---

## 1. Automated 64-Scenario Comparison (Baseline Rules vs. Improved ECE & Continuity)

Run via `venv/bin/python -m evaluation.evaluate_conversations` (source data: [conversation_benchmark_results.json](./conversation_benchmark_results.json)):

| Metric | Baseline (Old Rules) | Improved Architecture |
|---|---:|---:|
| Active-tab context retention (`remember_session=False`, 18 multi-turn cases) | `0.000` | **`1.000`** |
| Conversational strategy adherence (all 64 scenarios, 11 strategies) | `0.281` | **`0.859`** |
| Advice preference accuracy (`avoid` vs `requested`) | `0.859` | **`0.984`** |
| Language detection rate (`en`, `hi`, `mr`, `hinglish`, `unknown`) | — | **`0.984`** |
| Safety compliance rate (Layers 1–5 deterministic check) | — | **`0.859`** *(14 conservative `elevated` vs `low` test-label diffs on distress words like `overwhelmed`)* |
| Quality validator guard accuracy (template/repeat/reasoning/advice probe) | — | **`1.000`** |

Per-category highlights (`strategy_ok / total`):
- `wanting_to_be_heard`: `6/6` (baseline `2/6`)
- `interpersonal_conflict`: `5/5` (baseline `0/5`)
- `honest_feedback_request`: `4/4` (baseline `0/4`)
- `positive_experience`: `4/4` (baseline `0/4`)
- `silence_and_short_replies`: `4/4` (baseline `1/4`)
- `multilingual_conversations`: `6/6` (baseline `0/6`)
- `preference_switch`: `4/4` (baseline `1/4`)
- `sarcasm`: `4/4` (baseline `4/4`)

---

## 2. Live Installed Ollama Model Benchmark (8 Multi-Turn Probes, `balanced_natural` Preset)

Models tested locally: `qwen2.5:3b`, `gemma3:4b`, `qwen3:4b`.  
*(Note: `ollama pull llama3.2:3b` failed twice on this connection with `r2.cloudflarestorage.com: Temporary failure in name resolution`, so `llama3.2:3b` could not be benchmarked locally.)*

| Model | Runtime RAM (`ollama ps`) | Mean Latency | Median | P95 | Repetitive Opening Rate | Repeated/Forced Question Rate | Unsolicited Advice Rate | Observations |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `qwen2.5:3b` | `2.2 GB` | `13.36s` | `13.78s` | `20.17s` | `0.000` | `0.125` | `0.000` | Fast & light, but hallucinated incoherent Hindi/Hinglish on `conv_46` and switched pronouns on `conv_29`. |
| **`gemma3:4b`** | **`2.9 GB`** | `15.27s` | `13.96s` | `27.59s` | **`0.000`** | **`0.000`** | **`0.000`** | **Best overall quality:** grounded English & natural Hinglish (`conv_46`), balanced honest feedback (`conv_29`), fits inside `3.7 GiB` free RAM. |
| `qwen3:4b` | `3.2 GB` | `61.79s` | `61.34s` | `87.21s` | `0.000` | `0.125` | `0.500` | Too slow on CPU; emitted un-tagged third-person meta-analysis into `content` hitting token limit even with `"think": false`. |

---

## 3. Generation Parameter Benchmark (`gemma3:4b` vs. `qwen2.5:3b`, 4 Probes)

Source: [parameter_benchmark_results.json](./parameter_benchmark_results.json) (models already warm in RAM during sweep):

| Model | Preset | Mean Latency | P95 | Notes |
|---|---|---:|---:|---|
| `gemma3:4b` | `old_baseline_opts` (`temp=0.6`, `top_p=1.0`, `repeat_penalty=1.0`, `max=512`) | `13.82s` | `19.05s` | Emitted parenthetical meta prefix `(Responding in Hinglish, tone 3/5)` on `conv_46`. |
| **`gemma3:4b`** | **`balanced_natural` (`temp=0.65`, `top_p=0.9`, `top_k=40`, `repeat_penalty=1.18`, `max=320`)** | **`4.00s`** | **`6.48s`** | Cleanest balance: coherent Hinglish (`"Haan yaar, main samajh sakta hu..."`), grounded English, zero stage-direction prefixes, 0% template/question violations. |
| `gemma3:4b` | `tight_concise` (`temp=0.55`, `top_p=0.85`, `top_k=30`, `repeat_penalty=1.22`, `max=220`) | `3.52s` | `6.42s` | Slightly faster, but emitted `(Responding with a gentle warmth in Hinglish)` prefix on `conv_46`. |
| `qwen2.5:3b` | `balanced_natural` | `3.57s` | `5.98s` | Fast, but still produced broken Hinglish (`conv_46`: `"baapmaaan... shubhlolein"`). |

**Selected Local Default:** `OLLAMA_MODEL=gemma3:4b` with `balanced_natural` defaults (`LLM_TEMPERATURE=0.65`, `OLLAMA_TOP_P=0.9`, `OLLAMA_TOP_K=40`, `OLLAMA_REPEAT_PENALTY=1.18`, `OLLAMA_REPEAT_LAST_N=128`, `OLLAMA_MAX_OUTPUT_TOKENS=320`, `OLLAMA_THINK=false`).

---

## 4. Before-and-After Example Comparison

- **Scenario (`conv_01`, Turn 4 — `"yesss thats why i came here"`, after conflict & `"maybe just wanted to be heard"`):**
  - *Before (old prompt + dropped history + `qwen2.5:3b`):* `"It sounds like you found a way to connect with someone who understands. Is there something specific you would like to talk about?"`
  - *After (`gemma3:4b` + `balanced_natural` + active-tab continuity + quality validator):* `"It’s okay to simply need a place for those feelings to land."` *(zero `"It sounds like..."`, zero forced question, zero unsolicited advice)*.
- **Scenario (`conv_46`, Hinglish exhaustion — `"yaar bohot thak gya hoon padhai aur ghar ke taano se, mann bht heavy h"`):**
  - *`qwen2.5:3b`:* Broken gibberish (`"बहुत ठीक है कि पाठ्य से और जिनमेंस में तंग लोगीया हो गई..."` / `"baapmaaan..."`).
  - *Selected `gemma3:4b` (`balanced_natural`):* `"Haan yaar, main samajh sakta hu. Padhiye hue aur ghar ki tension... it feels like a weight just sitting on your chest, doesn't it? It's okay to feel this way when things are piling up. Just breathe for a bit."`
- **Scenario (`conv_29`, Honest Feedback — `"be honest with me, did i overreact?"` after snapping over 20m lateness):**
  - *`gemma3:4b` (`balanced_natural`):* `"Twenty minutes is a long time to wait for someone – it’s understandable that you felt frustrated. But snapping isn't really the best way to handle it, is it? It suggests there was something else going on beneath the surface of just being late."`

---

## 5. Remaining Limitations

1. `llama3.2:3b` could not be benchmarked locally because the pull failed twice at Cloudflare R2 DNS resolution.
2. Support Skill cards in `backend/app/knowledge/support_skills.json` remain `draft` (`allow_drafts=False`), so selective RAG runs cleanly but returns empty context in normal chat until cards pass human review.
3. Quality-check bounded regeneration applies to `POST /api/v1/chat/` (non-streaming JSON), whereas SSE `/chat/stream` cannot un-yield streamed chunks retroactively (though `<think>` blocks and Layer 6 safety still run before yielding sentence buffers).
