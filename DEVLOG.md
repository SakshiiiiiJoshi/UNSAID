# UNSAID — Dev Log & Technical Summary

> Last updated: 16 Dec 2026  
> Stack: FastAPI · PostgreSQL (asyncpg) · SQLAlchemy 2.0 async · Alembic · Multi-Provider Async LLM Layer (Gemini, Groq, NVIDIA NIM, Local Ollama)

---

## What UNSAID Is

A **privacy-first mental health companion** for teenagers and young adults.  
Core principle: make users more capable *outside* the app — not more dependent on it.

---

## Project Structure

```
UNSAID/
├── README.md
├── DEVLOG.md                        ← this file
├── design/                          ← all product design docs (complete)
│   ├── blueprint.md                 ← product vision, therapeutic backbone, roadmap
│   ├── modes.md                     ← 7 companion personalities with safety rules
│   ├── features.md                  ← core features + 6 signature differentiators
│   ├── safety.md                    ← safety architecture, crisis escalation
│   ├── privacy.md                   ← encryption architecture, DPDP compliance
│   └── ui-ux-masterplan.md          ← screen specs, design system, 8-week roadmap
└── backend/
    ├── .env.example                 ← copy → .env, fill in keys
    ├── requirements.txt
    ├── Dockerfile
    ├── alembic.ini
    ├── alembic/
    │   ├── env.py                   ← async Alembic config, reads from app settings
    │   └── versions/
    │       └── 9107b52d5e53_initial_tables.py  ← users + memories tables
    └── app/
        ├── main.py                  ← FastAPI app, CORS, route registration
        ├── core/
        │   ├── config.py            ← Pydantic settings (reads .env)
        │   ├── security.py          ← bcrypt + JWT
        │   └── exceptions.py        ← custom HTTP exceptions
        ├── db/
        │   ├── session.py           ← async SQLAlchemy engine (asyncpg)
        │   └── models/
        │       ├── user.py          ← User model
        │       └── memory.py        ← Memory model (stores ciphertext only)
        ├── schemas/
        │   ├── chat.py              ← ChatRequest/Response, CheckIn, Rehearsal schemas
        │   ├── user.py              ← UserCreate, UserLogin, UserOut, Token
        │   └── memory.py            ← MemoryCreate, MemoryOut, PrivacyReceipt
        ├── api/
        │   ├── dependencies.py      ← get_current_user (JWT → async DB lookup)
        │   └── routes/
        │       ├── chat.py          ← /chat, /chat/stream, /checkin, /rehearsal
        │       ├── memory.py        ← Memory Vault CRUD + privacy receipt
        │       └── user.py          ← /register, /login, /me
        └── services/
            ├── llm_service.py       ← Gemini integration (real, with streaming)
            ├── memory_vault.py      ← async Memory Vault service
            └── rag_pipeline.py      ← empty (Phase 4)
```

---

## Session Log

### Session 1 — Design & Docs
- Created all 6 design documents in `/design/`
- Blueprint, modes, features, safety, privacy, UI/UX masterplan
- Defined 7 companion modes, 3-path privacy architecture, DPDP checklist

### Session 2 — Backend Skeleton
- Initialized FastAPI project with `app/` structure
- Set up SQLite (temporary), SQLAlchemy sync engine
- Created `User` and `Memory` models
- Wrote all Pydantic schemas (chat, user, memory)
- Implemented user auth: register / login / JWT / `get_current_user`
- Implemented Memory Vault CRUD routes
- Wrote `llm_service.py` shell — safety router, 7 mode prompts, pipeline structure — but `call_llm()` was a placeholder returning a hardcoded string

### Session 3 — PostgreSQL Migration
**Dropped SQLite. Switched to PostgreSQL + asyncpg (async driver).**

| What changed | How |
|---|---|
| `session.py` | Replaced sync `create_engine` + `Session` with `create_async_engine` + `AsyncSession` |
| `config.py` | `DATABASE_URL` → `postgresql+asyncpg://user:pass@host:5432/db` |
| `main.py` | Removed `create_tables()` from lifespan — Alembic owns schema now |
| All routes | Converted every DB call to `async`/`await` + `select()` (SQLAlchemy 2.0 style) |
| `dependencies.py` | `get_current_user` now fully async |
| `memory_vault.py` | All functions async; `purge_expired_memories` uses `delete()` not `query()` |
| `requirements.txt` | Added `asyncpg`, `alembic`, `psycopg2-binary`, `pytest-asyncio`, `httpx` |
| Alembic | Initialized + configured async env; first migration with `users` + `memories` tables |

### Session 4 — Real LLM Integration (Gemini)
**Replaced the `call_llm()` placeholder with a real Gemini API call.**

**Key decisions:**
- SDK: `google-genai >= 2.25.0` (new Interactions API, not the deprecated `google-generativeai`)
- Model: `gemini-3.8-flash` — fast, 1M context window, configurable via `GEMINI_MODEL` env var
- **`store=False` on every call** — Gemini does not store or train on conversations (Cloud Assist privacy guarantee)
- Conversation history is **client-managed** and injected as context text, never as server-side session state

**What was built:**

| Component | Detail |
|---|---|
| `call_llm()` | Real async Gemini call with `store=False`; graceful placeholder if key missing |
| `stream_llm()` | Streaming variant — yields SSE text chunks for real-time UI |
| Safety router | Keyword classifier: `urgent` (crisis keywords) → forced Soft mode + crisis preamble; `elevated` → blocks Sarcastic-Light |
| 7 mode prompts | Fully written system prompts for `soft`, `straight`, `coach`, `fire`, `sarcastic_light`, `quiet`, `rehearsal` |
| Universal guardrail | Appended to every prompt — no diagnosis, no meds advice, prompt injection protection |
| `POST /chat/stream` | **New** SSE streaming endpoint for real-time typing-style UI |
| `POST /chat/rehearsal` | Now generates dynamic simulation using Gemini (person/goal/intensity prompt) |
| `config.py` | Added `GEMINI_MODEL` setting |

### Session 5 — Phase 1: Zero-Budget Multi-Provider Architecture & Local Ollama
**Added modular asynchronous LLM provider layer under `app/services/providers/` and verified local Ollama CPU inference.**

**Live model verification (against provider `/models` and `/api/tags` catalogs):**
- **Groq:** `openai/gpt-oss-120b` (primary chat) & `openai/gpt-oss-20b` (classification) verified available (`HTTP 200`).
- **Gemini:** `gemini-3.8-flash` verified available (`store=False` preserved via `client.aio.interactions.create`).
- **NVIDIA NIM:** `nvidia/nemotron-3.5-lightning-30b-a3b` verified in public catalog (`HTTP 200`); `NVIDIA_API_KEY` remains unset in local `.env` until populated by the developer.
- **Ollama (local):** `http://127.0.0.1:11434` reachable (`HTTP 200`), `qwen2.5:3b` (`~1.93 GB`) verified installed.

**What was built:**
- `services/providers/base.py` — `BaseLLMProvider` ABC, `OpenAICompatibleProvider` shared async HTTP/SSE transport, typed error mapping (`401/403` auth, `429` rate limit, timeout, `404`/offline unavailable, malformed JSON/schema), bounded retries, and `TokenUsage`.
- `services/providers/{gemini,groq,nvidia,ollama}_provider.py` — async implementations; `OllamaProvider` enforces `127.0.0.1`/`localhost`/`::1` only, `num_ctx=4096`, `num_predict<=512`, and `90.0s` CPU timeout.
- `services/providers/factory.py` — explicit provider resolution (`ALLOWED_LLM_PROVIDERS`, `ALLOW_CLOUD_PROVIDERS`) with **zero silent cross-cloud fallback**.
- `services/llm_service.py` — integrated provider factory, per-user/global numeric `UsageTracker` (zero conversation content stored), optional structured safety classification, post-generation `validate_response_safety()` + incremental sentence-boundary streaming validation, and deterministic safe/crisis fallback responses.
- `core/logging.py` — `SecretRedactingFilter` scrubbing bearer tokens and provider API keys from log records.
- `core/security.py` — replaced broken `passlib` + `bcrypt 5.0` combination with direct `bcrypt` hashing/verification.
- `app/tests/` — 21 mocked pytest tests (`test_providers.py`, `test_llm_service_and_routes.py`) + 1 optional live Ollama test (`test_ollama_live.py`, gated by `RUN_LIVE_OLLAMA=1`).

**Verified Local Ollama Performance (Arch Linux x86_64, AMD Ryzen 5 5600H CPU, ~16 GB RAM, `qwen2.5:3b`):**
- Fictional non-streaming generation: `4.93s` (`4933.26 ms`) for `38` prompt tokens + `86` completion tokens (`124` total, ~17–18 tok/s).
- Combined live generate + stream fictional test (`test_ollama_live.py`): `3.92s` (`PASSED`).
- **Performance limitations:** Pure CPU inference (~17–18 tok/s) means a full 512-token reply takes ~28–30s; cold model loading into RAM adds initial startup latency, so `OLLAMA_TIMEOUT_SECONDS=90.0` and `OLLAMA_MAX_OUTPUT_TOKENS=512` are recommended defaults.

**Remaining Phase 1/2 Limitations:**
- PostgreSQL server is not running locally in this environment (`pg_isready` no response); DB migrations have been verified via `alembic upgrade head --sql` and runtime API tests via in-memory `aiosqlite`.
- `Memory.retention` persistence & `7_days`-scoped `purge_expired_memories()` filter, timezone-aware `TIMESTAMPTZ` column migration, `CheckIn` persistence, `PrivacyReceipt` aggregation, `User.is_active` check, and frontend/RAG remain scheduled for later phases.

### Session 6 — Phase 2: Emotional Context Engine & 6-Layer Safety Architecture
**Implemented modular Emotional Context Engine (`services/emotional_engine/`), 6-layer Safety package (`services/safety/`), and LLM-free Help Now endpoint.**

**What was built:**
- `services/emotional_engine/` (`emotion_classifier.py`, `intent_classifier.py`, `context_analyzer.py`, `strategy_selector.py`, `engine.py`) — extracts tentative, non-diagnostic `EmotionalContext` (`possible_signals`, `conversational_intent`, `emotional_intensity`, `support_need`, `support_strategy`, structured `InternalStrategyPlan` avoiding unsolicited advice/motivational speeches, `uncertainty`, `language_detected` across English/Hindi/Marathi/Hinglish, and `explicit_preferences`). Runs deterministically with 0 extra API calls by default; invokes optional structured classifier only when enabled and uncertain.
- `services/safety/` (`risk_classifier.py`, `crisis_router.py`, `output_validator.py`, `resources.py`) — 6-layer safety architecture:
  1. Deterministic multilingual rules (self-harm crisis, abuse/safeguarding, NICE medical symptom overlap, prompt injection, plus idiomatic hyperbole & negation handling).
  2. Context-aware risk evaluation across recent conversation history and ECE signals.
  3. Conservative escalation under ambiguity or negated crisis mentions.
  4. Independent LLM-free Help Now (`build_help_now_response`, `GET /api/v1/chat/help-now`) with configurable regional crisis resources (`CRISIS_REGION`, `CRISIS_RESOURCES` in `config.py`).
  5. Personality safety override separating delivery style from safety policy.
  6. Output validation enforcing anti-dependency, anti-exclusivity, anti-shaming/manipulation, no harmful reinforcement, no medical diagnosis, no unsafe medication guidance, and no anger/self-harm escalation.
- `app/tests/test_ece_and_safety.py` — 19 synthetic test cases across English, Hindi, Marathi, and Hinglish covering ordinary/ambiguous distress, crisis signals, idiomatic sarcasm, negation, abuse disclosures, medical overlap, prompt injection, all 7 output safeguards, and LLM-free Help Now.

**Companion Mode Consistency Notes (No Existing Modes Removed/Renamed):**
- `design/blueprint.md` (draft) defines 7 modes (`soft`, `straight`, `coach`, `fire`, `sarcastic_light`, `quiet`, `rehearsal`).
- `design/modes.md` (canonical) defines 6 modes + `auto` (`care`, `empathy`, `rage`, `angry`, `sarcastic`, `calm`, `auto`).
- Backend `schemas/chat.py` and `llm_service.py` currently preserve all 14 identifiers so existing clients do not break; `schemas/user.py` (`UserPreferencesUpdate.preferred_mode` description) still lists only the 7 draft names.

**Verified Test Results (Post-Phase 2):**
- `./venv/bin/pytest -v`: **43 passed, 1 skipped** (`test_ollama_live.py` optional) in `1.47s`.

### Session 7 — Phase 3: Check-ins, Blank Mode, Conversation Gym, Memory Consent/TTL, Privacy Receipts & Structured Logging
**Completed items 3.1–3.8 across backend models, Alembic migrations, services, routes, logging, and tests.**

| Item | Implementation |
|---|---|
| **3.1 Check-in persistence** | `db/models/checkin.py`, migration `a4c2f9e18b01`, `services/checkin_service.py`, `POST/GET/DELETE /api/v1/chat/checkin`, `GET /api/v1/chat/checkin/patterns` (non-diagnostic, evidence-linked), `checkin_tracking_enabled` opt-out via `PATCH /api/v1/users/me/preferences` |
| **3.2 Blank Mode** | `services/blank_mode.py`, `GET/POST /api/v1/chat/blank` (`one_question`, `say_it_for_me`, `give_options`, `body_first`, `stay_with_me`) with deterministic fallback & safety checks |
| **3.3 Conversation Gym** | Multi-turn `conversation_history`, `user_message`, `[Coach Pause]` feedback, dynamic control/uncontrollable breakdown, and exportable phrasing in `generate_rehearsal_response()` |
| **3.4 Memory consent** | Persisted `Memory.retention` (`7_days`, `until_delete`, `vault`), Base64/size validation, `PATCH /api/v1/memory/{id}`, `DELETE /api/v1/memory/`, and `User.is_active` enforcement in `get_current_user()` |
| **3.5 Automatic memory expiration** | Fixed `purge_expired_memories()` to delete ONLY `retention == "7_days"` older than 7 days, added `TIMESTAMPTZ` migration, and wired lifespan background purge loop in `main.py` + `POST /api/v1/memory/purge-expired` |
| **3.6 Privacy receipts** | `db/models/privacy_event.py` non-content audit ledger, real aggregation in `GET /api/v1/memory/receipt/latest`, `GET /api/v1/memory/receipt/log`, and `ChatResponse.privacy_receipt` |
| **3.7 Structured logging** | `JsonStructuredFormatter`, `request_id` correlation middleware, and automatic redaction of secrets + sensitive structured keys in `core/logging.py` |
| **3.8 Backend testing** | `test_phase3_features.py` added; full suite **48 passed, 1 skipped** (`test_ollama_live.py` optional) |

### Session 8 — Phase 4: Local Zero-Budget RAG & Multilingual Knowledge Intelligence
**Implemented local `BAAI/bge-m3` embeddings, Support Skill Library, NumPy retrieval + `.npz` cache, async RAG pipeline, 100-query EN/HI/MR/Hinglish evaluation, and `pgvector` readiness assessment.**

**Verified environment & model metrics:**
- `Python 3.14.10`, `torch 2.15.0+cpu`, `sentence-transformers 6.3.0`, `numpy 2.5.3`, `transformers 5.27.1`, `huggingface-hub 2.7.0`.
- `BAAI/bge-m3` offline CPU (`revision=5617a9f61b028005a4858fdac845db406aefb181`): `1024`-dim `float32` normalized vectors, single-query retrieval `113.73 ms` avg / `119.09 ms` P95, `~2.0 GB` RSS.

**What was built:**
- `backend/experiments/{similarity_demo.py,semantic_search_demo.py,rag_demo.py}` — manual NumPy cosine similarity, multilingual semantic search, and isolated draft-card RAG demo.
- `backend/app/knowledge/{support_skills.json,README.md}` — 24 non-clinical Support Skill cards (`review_status="draft"` strictly excluded in normal runtime until qualified human review).
- `backend/app/services/rag/` (`embeddings.py`, `knowledge_loader.py`, `index_cache.py`, `retriever.py`) + `services/rag_pipeline.py` — thread-safe lazy CPU embeddings, bounded concurrency (`RAG_MAX_CONCURRENT_INFERENCE=1`), `.npz` (`allow_pickle=False`) + JSON cache invalidation, prompt-injection sanitization, urgent-risk RAG bypass, and integration with `llm_service.py` (chat, streaming, Conversation Gym `coach_pause`) and `blank_mode.py`.
- `backend/evaluation/{retrieval_dataset.json,evaluate_retrieval.py,evaluation_report.md,vector_db_assessment.md}` — 100-query EN/HI/MR/Hinglish benchmark (`calibration=40`, `held_out=60`) and `pgvector` readiness study (`PostgreSQL 18.7`, `pgvector 1.0.0-1` deferred until `>5,000` cards).
- `backend/app/tests/test_{embeddings,knowledge_loader,index_cache,retriever,rag_pipeline}.py` — mocked unit + integration tests (plus optional `RUN_LIVE_EMBEDDINGS=1` test).

### Session 9 — Phase 4.13: Backend Stabilization Before Frontend Development
**Verified live PostgreSQL migrations, added real `asyncpg` Postgres tests, hardened plaintext check-in persistence, fixed privacy receipt `session_remembered` accuracy, exported OpenAPI spec, and compared RAG `Top-K=3 / 0.50` vs `Top-K=5 / 0.40`.**

- **PostgreSQL verified (`localhost:5432`, `unsaid` dev DB):** Active at Alembic head `a4c2f9e18b01`; verified `users`, `memories`, `checkins`, `privacy_events` (`TIMESTAMPTZ` columns, `0` pre-existing rows); added `@pytest.mark.postgres` integration test (`test_postgres_integration.py`).
- **Privacy hardening:** Added `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false` default so plaintext mood/body/safety/note data is NOT persisted to DB until client-side E2EE is built; clarified `Base64` validation is format-checking only (not encryption); wired `chat_ephemeral` event when `remember_session=False`.
- **RAG benchmark comparison (`60` held-out queries):** Documented `Top-K=3, threshold=0.50` (`Precision=0.3013`, `MRR=0.8077`, `Abstention=1.0000`) vs `Top-K=5, threshold=0.40` (`Precision=0.2385`, `MRR=0.8843`, `Abstention=0.2500`) in `evaluation_report.md`.
- **API contract & docs:** Annotated `401`/`404`/`409` + SSE OpenAPI responses, added `http://localhost:5173` CORS dev origin, exported `backend/docs/openapi.json`, and wrote `backend/docs/frontend-api-integration.md`.
- **Canonical modes proposal:** Documented legacy (`blueprint.md`) vs canonical (`modes.md`) inconsistencies; awaiting user approval before changing personality semantics.

---

## API Endpoints (current)

| Method | Path | Auth | Status |
|---|---|---|---|
| `GET` | `/health` | — | ✅ |
| `POST` | `/api/v1/users/register` | — | ✅ |
| `POST` | `/api/v1/users/login` | — | ✅ |
| `GET` | `/api/v1/users/me` | JWT | ✅ |
| `POST` | `/api/v1/chat/` | JWT | ✅ Real Gemini |
| `POST` | `/api/v1/chat/stream` | JWT | ✅ SSE streaming + safety validation |
| `GET` | `/api/v1/chat/help-now` | — | ✅ Independent LLM-free Help Now |
| `GET` | `/api/v1/chat/blank` | JWT | ✅ Blank Mode starter deck |
| `POST` | `/api/v1/chat/blank` | JWT | ✅ Blank Mode guided tools |
| `POST` | `/api/v1/chat/checkin` | JWT | ✅ Persisted (respects tracking opt-out) |
| `GET` | `/api/v1/chat/checkin` | JWT | ✅ Check-in history |
| `GET` | `/api/v1/chat/checkin/patterns` | JWT | ✅ Non-diagnostic weekly patterns |
| `DELETE` | `/api/v1/chat/checkin` | JWT | ✅ Clear check-in history |
| `POST` | `/api/v1/chat/rehearsal` | JWT | ✅ Multi-turn Conversation Gym + Coach Pause |
| `PATCH` | `/api/v1/users/me/preferences` | JWT | ✅ Tracking consent preferences |
| `POST` | `/api/v1/memory/` | JWT | ✅ |
| `GET` | `/api/v1/memory/` | JWT | ✅ |
| `GET` | `/api/v1/memory/{id}` | JWT | ✅ |
| `PATCH` | `/api/v1/memory/{id}` | JWT | ✅ Edit / update retention |
| `DELETE` | `/api/v1/memory/{id}` | JWT | ✅ |
| `DELETE` | `/api/v1/memory/` | JWT | ✅ Clear vault (crypto-delete pair) |
| `POST` | `/api/v1/memory/purge-expired` | JWT | ✅ Trigger 7-day TTL purge |
| `GET` | `/api/v1/memory/receipt/latest` | JWT | ✅ Real aggregated Privacy Receipt |
| `GET` | `/api/v1/memory/receipt/log` | JWT | ✅ Non-content privacy event ledger |

---

## Privacy Architecture (implemented so far)

| Guarantee | Status |
|---|---|
| Server stores only ciphertext in Memory Vault | ✅ Model has `encrypted_data`, no plaintext field |
| No conversation training by Gemini | ✅ `store=False` on every LLM call |
| Client-managed conversation history | ✅ History injected as context, no server session |
| JWT short-lived auth | ✅ 15-min default expiry |
| Password hashing | ✅ bcrypt |
| User public key field for future E2EE sync | ✅ `public_key` column in User model |
| Client-side encryption before upload | ❌ No client yet |
| Memory TTL enforcement | ❌ `purge_expired_memories()` exists but no scheduler |
| Privacy receipt with real data | ❌ Stub only |

---

## Environment Setup

```bash
# 1. Create PostgreSQL database
psql -U postgres -c "CREATE USER unsaid WITH PASSWORD 'unsaid';"
psql -U postgres -c "CREATE DATABASE unsaid OWNER unsaid;"

# 2. Configure environment
cp .env.example .env
# Edit .env — set GEMINI_API_KEY and SECRET_KEY at minimum

# 3. Install dependencies
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 4. Run migrations
alembic upgrade head

# 5. Start server
uvicorn app.main:app --reload
```

---

## .env Variables

| Variable | Required | Default | Notes |
|---|---|---|---|
| `SECRET_KEY` | ✅ | — | Long random string for JWT signing |
| `DATABASE_URL` | ✅ | `postgresql+asyncpg://unsaid:unsaid@localhost:5432/unsaid` | PostgreSQL runtime; `aiosqlite` in tests |
| `LLM_PROVIDER` | — | `gemini` | `gemini`, `groq`, `nvidia`, or `ollama` |
| `ALLOWED_LLM_PROVIDERS` | — | `["gemini","groq","nvidia","ollama"]` | Application-level provider allowlist |
| `ALLOW_CLOUD_PROVIDERS` | — | `true` | Set `false` to restrict to local `ollama` |
| `GEMINI_API_KEY` | — | — | Required when using `gemini` |
| `GEMINI_MODEL` | — | `gemini-3.8-flash` | Verified Gemini model |
| `GROQ_API_KEY` | — | — | Required when using `groq` |
| `GROQ_MODEL` | — | `openai/gpt-oss-120b` | Primary Groq conversation model |
| `GROQ_CLASSIFIER_MODEL` | — | `openai/gpt-oss-20b` | Groq structured classification model |
| `NVIDIA_API_KEY` | — | — | Required when using `nvidia` (`NEMOTRON_API_KEY` alias accepted) |
| `NVIDIA_MODEL` | — | `nvidia/nemotron-3.5-lightning-30b-a3b` | Configurable NVIDIA NIM Nemotron model |
| `OLLAMA_ENABLED` | — | `true` | Optional local on-device inference (no API key) |
| `OLLAMA_BASE_URL` | — | `http://127.0.0.1:11434` | Localhost-only enforced |
| `OLLAMA_MODEL` | — | `qwen2.5:3b` | Default local Ollama model (`num_ctx=4096`, `num_predict<=512`, `90s` timeout) |
| `BACKEND_CORS_ORIGINS` | — | `["http://localhost:3000"]` | Frontend origin(s) |

---

## ✅ Done / ❌ Remaining

> This section is the live tracker. Updated every session.

### Backend

| Status | Item | Notes |
|---|---|---|
| ✅ | FastAPI app setup | CORS, lifespan, route registration |
| ✅ | PostgreSQL async engine | `asyncpg` driver, `create_async_engine` |
| ✅ | Alembic migrations | `initial_tables` migration — `users` + `memories` |
| ✅ | User model | `id`, `username`, `hashed_password`, `public_key`, `is_active` |
| ✅ | Memory model | `encrypted_data`, `encrypted_category`, `retention`, `owner_id` |
| ✅ | JWT auth | Register, login, `get_current_user` dependency |
| ✅ | Password hashing | Direct `bcrypt` hashing/verification |
| ✅ | Memory Vault CRUD | Create, list, get, delete — server stores ciphertext only |
| ✅ | Memory 7-day TTL function | `purge_expired_memories()` written |
| ✅ | Multi-provider LLM layer | Async `Gemini`, `Groq`, `NVIDIA NIM`, and local `Ollama` (`qwen2.5:3b`) |
| ✅ | Streaming LLM | `stream_chat_response()` + `POST /chat/stream` SSE with safety validation |
| ✅ | Safety router + output filter | 6-layer multilingual router (EN/HI/MR/Hinglish) + anti-dependency/7-rule output validator |
| ✅ | Emotional Context Engine | Non-diagnostic signal, intent, intensity, strategy & uncertainty detection |
| ✅ | Independent Help Now | `GET /api/v1/chat/help-now` works without auth or LLM |
| ✅ | Anti-dependency guardrails | Enforced in `UNIVERSAL_GUARDRAIL` and Layer 6 output validator |
| ✅ | Companion mode prompts | Mode prompts + `tone_intensity` + safety overrides |
| ✅ | Rehearsal endpoint | Safety-checked simulation via provider factory |
| ✅ | Universal LLM guardrail | No diagnosis, no meds, prompt injection protection |
| ✅ | Pydantic schemas | Chat, User, Memory, CheckIn, Rehearsal |
| ✅ | Privacy-safe logging | `SecretRedactingFilter` in `core/logging.py` (no message/secret logging) |
| ✅ | Automated test suite | Mocked provider/safety/route suite + optional live Ollama test |
| ✅ | CheckIn DB persistence | `CheckIn` model, migration `a4c2f9e18b01`, CRUD, weekly patterns & opt-out |
| ✅ | Memory TTL scheduler | `purge_expired_memories()` filtered by `retention == "7_days"` + lifespan background task |
| ✅ | Privacy receipt (real data) | `PrivacyEvent` ledger + aggregated `get_latest_privacy_receipt()` |
| ✅ | Blank Mode endpoint | `GET/POST /api/v1/chat/blank` (`say_it_for_me`, `give_options`, `body_first`, `stay_with_me`) |
| ✅ | Structured logging | JSON formatter + `request_id` correlation + sensitive-key redaction |
| ✅ | "Do not remember" toggle | `remember_session` suppresses history & reflected in session `privacy_receipt` |
| ✅ | RAG pipeline | Local `BAAI/bge-m3` + NumPy + `.npz` cache (`draft` cards excluded until reviewed) |
| ❌ | Clinical knowledge review | 24 cards in `support_skills.json` remain `draft` pending human/clinical review |
| ❌ | Multi-device sync | `public_key` column exists but no key exchange logic |

### Frontend

| Status | Item | Notes |
|---|---|---|
| ✅ | Phase 5 Foundation & Quiet Room UI | Next.js App Router (JS), Tailwind CSS, shadcn/ui primitives, `motion`, `pnpm` |
| ✅ | "Cloud AI used" / Inference label in UI | Shown on header pill, message badges, Blank Mode, Gym (`on_device` vs `cloud` vs `local_fallback`) |
| ✅ | Companion atmosphere selector UI | `Auto`, `Care`, `Empathy`, `Calm`, `Sarcastic`, `Rage`, `Angry` (confirm modal/banner on high-intensity) |
| ✅ | Check-in & Pattern Weather UI | Wired to `/api/v1/chat/checkin` and `/patterns`, respects disabled plaintext flag |
| ✅ | Offline / Always-accessible Help Now | Zero-motion dialog + standalone `/help-now` page (`GET /api/v1/chat/help-now` + built-in fallback) |
| ✅ | Client-side AES-GCM encryption | Implemented via Web Crypto API (`vault-crypto.js` + IndexedDB PBKDF2-wrapped keyring + scoped crypto-delete + Recovery Key) |
| ✅ | Streaming chat UI (SSE) | `streamChatMessage()` `ReadableStream` SSE consumer + standard safety card toggle on Quiet Room (`/`) |

### Infrastructure

| Status | Item | Notes |
|---|---|---|
| ✅ | Dockerfile | Present in `/backend` |
| ✅ | `.env.example` | All variables documented |
| ❌ | Docker Compose | No `docker-compose.yml` (Postgres + API together) |
| ❌ | Background task scheduler | For memory TTL purge |
| ❌ | Production secret management | `SECRET_KEY` is a placeholder in config |
| ❌ | Vector DB / embeddings store | Needed for RAG |
| ❌ | CI/CD pipeline | Not set up |

---

## Key Design Decisions & Why

| Decision | Reason |
|---|---|
| `store=False` on all Gemini calls | Cloud Assist path — must not train on private mental health conversations |
| Client-managed conversation history | Server never accumulates session state; no leakage on breach |
| Server stores only ciphertext in Memory Vault | Server-side breach can't expose vault content without client key |
| `public_key` on User model | Groundwork for future cross-device E2EE sync (Signal-style) |
| Alembic instead of `create_tables()` | Production-grade: migrations are versioned, reversible, auditable |
| Async SQLAlchemy throughout | FastAPI is async — sync DB calls block the event loop |
| `gemini-3.8-flash` | 1M context window handles long conversation history; fast enough for real-time chat |
| No E2EE claim for cloud AI chat | Honest per the three-path architecture — Cloud Assist label required in UI |

---

## Phase 5 — Frontend Foundation and Design System

**Stack:** Next.js `15.5.29` App Router (JavaScript), React `19`, Tailwind CSS v4, shadcn/ui Radix primitives, `motion`, `pnpm`. Zero paid UI libraries, zero third-party analytics, zero external Google Font build dependency (`next build` runs offline).

### Implemented Screens & Routes
- **`/` — Quiet Room Dashboard:** Centerpiece `AmbientOrb` (`motion` gated by `prefers-reduced-motion` and explicit Reduce Motion toggle), `"What's unsaid today?"` hero composer wired to `POST /api/v1/chat/` (session memory only, never persisted to `localStorage`), pastel-tinted sanctuary cards (`Blank Mode`, `Conversation Gym`, `Emotional Check-in`, `Pattern Weather`, `Memory Vault`), bottom `AtmosphereBar` with soft confirmation before activating `Rage` or `Angry`, `GhibliSanctuaryCard` rainy-window SVG pause card, and offline Web Audio `MusicalLandscapes`.
- **`/auth` — Registration & Login:** Accessible forms connected to `POST /api/v1/users/register` and `/login`, inline blur validation, first-error focus, `aria-describedby` hints/errors, and password reveal warning.
- **`/onboarding` — Privacy-Aware Onboarding:** 3-step transparent briefing covering ephemeral room sessions, disabled plaintext check-in storage (`ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false`), Base64 vs future WebCrypto E2EE reality, and Local Ollama vs Cloud provider routing.
- **`/help-now` & Global `HelpNowDialog`:** Zero-motion crisis & grounding panel reachable from header, footer, and offline banner, connected to `GET /api/v1/chat/help-now` with built-in offline regional resources (`Tele-MANAS`, `Kiran`, `iCall`, `112`, `988`).
- **`/settings` — Control & Boundaries:** Reduce Motion toggle (`data-reduce-motion`), preferred LLM provider selector, default atmosphere mode, and check-in tracking consent (`PATCH /api/v1/users/me/preferences`).
- **`/blank`, `/check-in`, `/gym`, `/vault`:** Connected workspaces with honest preview/pending notices (explicitly flagging offline Blank Mode previews and that Memory Vault performs Base64 format encoding pending WebCrypto E2EE).

### Verification
- `pnpm --dir frontend test`: 6 passed, 0 failed (tokens, `api-client` Bearer auth/errors/offline handling, static guard forbidding `localStorage` calls or client API secrets).
- `pnpm --dir frontend lint`: ESLint 9 passed with 0 errors.
- `pnpm --dir frontend build`: Next.js production build succeeded cleanly (12/12 static routes prerendered).

---

## Phase 6 & Phase 7 — Signature Feature Interfaces, Web Crypto E2EE & Hardening

### Phase 7 — Privacy & Encryption Architecture
- **Threat Model & Spec:** Added [docs/PRIVACY_AND_ENCRYPTION.md](./docs/PRIVACY_AND_ENCRYPTION.md) and updated [design/privacy.md](./design/privacy.md) covering server compromise, unauthorized IDOR access, XSS in-memory exposure, lost devices, key loss, DB backup snapshots vs crypto-delete, and cloud AI vendor boundaries.
- **Client-Side Web Crypto Engine (`frontend/src/lib/vault-crypto.js`, `vault-storage.js`):** Implemented `PBKDF2-SHA256` (`210,000` iterations) wrapped `AES-GCM-256` Vault Master Key, exportable 256-bit Recovery Key, per-item scoped DEKs, fresh 12-byte IVs, and bound AAD (`unsaid:v1:user:...:scope:...:retention:...:key:...`). Wrapped bundles store exclusively in `IndexedDB`; unlocked `CryptoKey` bytes stay in React memory only.
- **Backend Consent & Ledger Hardening:**
  - Enforced `memory_consent_acknowledged == True` on `ChatRequest` whenever `selected_memories` is attached, flagging `shared_externally` and `shared_memory_count` on `PrivacyReceipt` only for cloud turns.
  - Added per-submit `allow_persistence` guard on `CheckInRequest` alongside `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE` (remains `False` by default) and `POST /api/v1/chat/session/discard`.
  - Wired `crypto_deleted` query/body flags on Vault delete routes to record `memory_crypto_deleted` events accurately.
  - Extended `SecretRedactingFilter` in `app/core/logging.py` to cover `recovery_key`, `passphrase`, `private_key`, `dek`, `plaintext`, and `selected_memories`.

### Phase 6 — Signature Feature Interfaces (JavaScript)
- **6.1 Companion Chat (`/`):** Personality selector + tone directness (`1-5`), temporary session by default, SSE `ReadableStream` streaming toggle (`/api/v1/chat/stream`), explicit unlocked Vault memory selector with mandatory provider plaintext disclosure checkbox, safe fallback notice, and live Privacy Receipt summary.
- **6.2 Blank Mode (`/blank`):** Feeling/sensation chips, single contextual question cycling, tone preference + editable expression draft, Skip/Restart/Discard, and optional prefill handoff to Companion Chat.
- **6.3 Conversation Gym (`/gym`):** Preset difficult scenarios, role/goal configuration, difficulty `1-5`, multi-turn transcript, optional constructive coach pause & phrasing cards, Retry & Exit discard.
- **6.4 Check-in & Pattern Weather (`/check-in`):** Subjective mood/body/intensity/need/safety check-ins with explicit OFF-by-default save consent; gentle atmospheric bars & descriptive trend cards without streaks or numerical mood grades.
- **6.5 Memory Vault (`/vault`):** Setup/Unlock/Lock/Recover 256-bit Vault keys, ciphertext-only upload, selective delete vs scoped **Crypto-Delete** vs master wipe, 7-day TTL purge, and 24h Privacy Receipt + chronological non-content event ledger.

### Artistic Editorial Redesign & Screen-by-Screen Elevation
- **Centralized Design System & Typography:** Rebuilt CSS variables and Tailwind `@theme` around `#121216` obsidian background, `#22202B` elevated surface, `#B7A2E8` lavender, `#B5C9A7` sage, `#D6A99B` rose clay, `#F0EBE7` primary text, and `#AAA5B2` secondary text, plus semantic error, success, focus, disabled, lighting, `relaxed` 18px reading scale, and grain texture tokens. Bundled local `@fontsource/cormorant-garamond` and `@fontsource/manrope`.
- **Signature `UnspokenOrbit` (`src/components/unspoken-orbit.js`, `src/lib/orbit-config.js`):** Large translucent dark glass outer sphere (`r=134`), inner suspended pearl core (`r=32`), and 6 asymmetrical front/back depth ellipses in lavender and champagne sheen; supports `idle`, `typing`, `processing`, `ready`, all 7 atmosphere modes, responsive mobile (`260–320px`) & desktop (`420–510px`) sizing, `compact` (`/auth`) and `mini` (conversation view) variants, and full reduced-motion stillness.
- **Screen Refinements Across All Routes:**
  - **Quiet Room & Composer (`/`):** Auto-resizing textarea (`"Start anywhere. It doesn't have to make sense yet."`), progressive privacy disclosure, compact dismissible onboarding entry, hairline doorways, expandable mobile Atmosphere selector with pre-selection mode explanations, and intimate editorial dialogue mode with `AbortController` stop, retry, new/discard session, and Receipt toggle.
  - **Blank Mode (`/blank`):** Literary journal spread with custom chalk botanical line illustration (`BotanicalJournalSketch`), `"Sometimes, words don't come easily."`, one-step progression, editable draft, and Back/Skip/Restart/Discard/Exit.
  - **Conversation Gym (`/gym`):** Private split rehearsal studio with hypothetical simulation boundaries, Coach Pause, alternative phrasing copy, and restart/discard controls.
  - **Emotional Check-in & Pattern Weather (`/check-in`):** Abstract mood colour fields, optional explicit save consent, `7d/14d/30d/90d` date windows, misty mountain contour SVG visualization fed strictly by recorded check-ins, visual guide, and timeline deletion.
  - **Memory Vault (`/vault`):** Sealed archival journal aesthetic adding inline folio editing (`updateMemoryItem`) + accessible `<Dialog>` confirmation for single, bulk, crypto-delete, and master key wipe operations.
  - **Auth, Onboarding, Settings & Help Now:** `compact` orbit on `/auth`, 8-point transparent `/onboarding`, 6-section `/settings` with `15.5px`/`17.5px` readability scale, and high-contrast zero-orbit `/help-now` with emergency call & one-tap trusted-person reach-out template.
  - **Soundscapes Redesign (`src/components/soundscapes.js`, `src/lib/soundscapes-config.js`, `public/images/soundscapes/*.jpg`):** Replaced the disconnected journal/music cards with a cohesive **Soundscapes** section (*"A little space from the noise."*) using locally generated `3:4` painterly photography (`midnight-rain.jpg`, `tranquil-pines.jpg`, `warm-clay-dusk.jpg`), clean image-led tiles, real Web Audio playback/volume/mute/stop controls without autoplay or fake progress bars, and refined `15.5px` (`17.5px` relaxed) Manrope + `Cormorant Garamond` typography scale. Removed obsolete unreferenced `ambient-orb.js`, `ghibli-sanctuary-card.js`, and `musical-landscapes.js`.

### Phase 7 & Vercel + Cloudflare Quick Tunnel Deployment Diagnostics
- **Client-Side Encrypted Memory Vault (`frontend/src/lib/vault-crypto.js`, `frontend/src/app/vault/page.js`, `docs/PRIVACY_AND_ENCRYPTION.md`):** Web Crypto API `AES-GCM-256` with `PBKDF2-SHA256` passphrase wrapping, random 96-bit IVs, AAD binding (`retention` + `scope`), Recovery Key wrapping, scoped Crypto-Delete, and explicit cloud plaintext disclosure; tested (`3/3` crypto specs + Phase 7 ownership/consent backend tests).
- **Root-Cause DNS Diagnosis & Tunnel Repair:** Diagnosed `curl: (6) Could not resolve host: plasma-scholarships-tree-sorted.trycloudflare.com` by verifying local ports (`ss -ltnp`), processes (`pgrep -af '[c]loudflared'`), and UDP DNS queries to `192.168.1.1`, `1.1.1.1`, and `8.8.8.8`. Confirmed local resolver & upstream DNS worked (`cloudflare.com` / `trycloudflare.com` returned `rcode=0`), while the prior `cloudflared` and `uvicorn` processes were inactive so Cloudflare had deregistered the ephemeral subdomain (`rcode=3 NXDOMAIN`). Started local `uvicorn` on `127.0.0.1:8000` (Alembic head `a4c2f9e18b01`, Postgres `5432`, Ollama `11434` `qwen2.5:3b`) and a fresh Quick Tunnel (`https://aberdeen-bob-brief-apt.trycloudflare.com`), verifying DNS resolution and `HTTP/2 200` on `/health` and `/docs`.
- **Public Exposure Hardening & SSE Compatibility:** Verified `SECRET_KEY` is non-default (64 chars), added sliding-window IP-hashed rate limiting (`AuthRateLimiter`, `AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE=30`) on `/api/v1/users/register` and `/login`, added `https://unsaid-eight-mu.vercel.app` to strict `BACKEND_CORS_ORIGINS`, added `isStreamingEnabledByConfig()` (`NEXT_PUBLIC_DISABLE_SSE=true` support) + safe one-shot JSON fallback in Quiet Room chat, and added Fish startup workflow scripts under `scripts/`.
- **Automated Checks Re-Verified:** Backend pytest `68 passed, 3 skipped`; Frontend `node --test` `25 passed, 0 failed`; ESLint passed cleanly.

### Conversational Intelligence, Multi-Turn Continuity & Local Ollama Upgrade
- **Root-Cause Fixes:** Fixed active-tab history dropping (`remember_session=False` previously cleared `conversation_history` on both `page.js` and `llm_service.py` while confusing ephemeral zero-DB storage with zero in-tab memory), removed hardcoded `'it sounds like...'` from `UNIVERSAL_GUARDRAIL`, added typo/slang & multi-turn preference tracking (`"wanted to be heard"` -> sticky `advice_preference="avoid"`, `question_necessity="none"`), and fixed `Self-hosted · Ollama` vs `Local · Ollama` display in `frontend/src/app/page.js`.
- **11-Strategy ECE & Quality Validator (`emotional_engine/`, `quality_validator.py`, `rag_pipeline.py`):** Extended `EmotionalContext` & `InternalStrategyPlan` with `conversational_strategy` across 11 distinct strategies (`active_listening`, `emotional_reflection`, `gentle_exploration`, `perspective_building`, `constructive_challenge`, `practical_problem_solving`, `quiet_presence`, `conversation_rehearsal`, `grounding`, `celebration`, `safety_intervention`), session topic/question tracking, selective RAG gating (`should_retrieve_rag`, `allow_drafts=False` preserved), and deterministic quality validation + 1 bounded corrective retry keeping Layer 6 safety independent and final.
- **Measured Ollama Model & Parameter Benchmark (`backend/evaluation/conversation_report.md`):**
  - 64-scenario deterministic eval: active-tab context retention `0.000 -> 1.000`, strategy adherence `0.281 -> 0.859`, advice-policy accuracy `0.859 -> 0.984`, language detection `0.984`, quality-guard `1.000`.
  - Live Ollama CPU benchmark (`qwen2.5:3b` vs `gemma3:4b` vs `qwen3:4b`; `llama3.2:3b` pull failed twice on `r2.cloudflarestorage.com` DNS): selected **`gemma3:4b`** (`2.9 GB` RAM, `4.00s` warm mean / `15.27s` cold sweep, `0.000` repetitive opening / forced question / unsolicited advice rates, natural EN + Hinglish) over `qwen2.5:3b` (broken Hindi/Hinglish) and `qwen3:4b` (`61.79s` mean, third-person meta-analysis leaks), with `balanced_natural` options (`temperature=0.65`, `top_p=0.9`, `top_k=40`, `repeat_penalty=1.18`, `max_tokens=320`, `think=false`).
- **Canonical Production Deployment & Live E2E Verification (`https://unsaid-quiet.vercel.app`):** Assigned `unsaid-quiet.vercel.app` to Vercel project `unsaid`, removed old aliases (`unsaid-eight-mu.vercel.app` now `HTTP 404`), configured Vercel Production env vars (`BACKEND_INTERNAL_URL` secret -> Cloudflare Quick Tunnel + `NEXT_PUBLIC_DISABLE_SSE=true`), and redeployed. Verified live end-to-end across `https://unsaid-quiet.vercel.app`: all `9/9` App Router pages (`HTTP 200`), `/health`, `/api/v1/chat/help-now`, synthetic user register/login/`/me`, Blank Mode, Conversation Gym (`ollama`), Check-in (`persisted=False`) & Pattern Weather, Memory Vault CRUD & Privacy Receipt, and 2-turn ephemeral Companion Chat (`ollama` / `gemma3:4b`, `active_listening`) — temporary E2E user cleaned up after check.
