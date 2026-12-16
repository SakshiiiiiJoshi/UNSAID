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

---

## API Endpoints (current)

| Method | Path | Auth | Status |
|---|---|---|---|
| `GET` | `/health` | — | ✅ |
| `POST` | `/api/v1/users/register` | — | ✅ |
| `POST` | `/api/v1/users/login` | — | ✅ |
| `GET` | `/api/v1/users/me` | JWT | ✅ |
| `POST` | `/api/v1/chat/` | JWT | ✅ Real Gemini |
| `POST` | `/api/v1/chat/stream` | JWT | ✅ SSE streaming |
| `POST` | `/api/v1/chat/checkin` | JWT | ⚠️ Not persisted to DB |
| `POST` | `/api/v1/chat/rehearsal` | JWT | ✅ Real Gemini |
| `POST` | `/api/v1/memory/` | JWT | ✅ |
| `GET` | `/api/v1/memory/` | JWT | ✅ |
| `GET` | `/api/v1/memory/{id}` | JWT | ✅ |
| `DELETE` | `/api/v1/memory/{id}` | JWT | ✅ |
| `GET` | `/api/v1/memory/receipt/latest` | JWT | ⚠️ Stub |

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
| ✅ | Safety router + output filter | Keyword + optional structured classifier + post-generation validation |
| ✅ | Companion mode prompts | Mode prompts + `tone_intensity` + safety overrides |
| ✅ | Rehearsal endpoint | Safety-checked simulation via provider factory |
| ✅ | Universal LLM guardrail | No diagnosis, no meds, prompt injection protection |
| ✅ | Pydantic schemas | Chat, User, Memory, CheckIn, Rehearsal |
| ✅ | Privacy-safe logging | `SecretRedactingFilter` in `core/logging.py` (no message/secret logging) |
| ✅ | Automated test suite | Mocked provider/safety/route suite + optional live Ollama test |
| ❌ | CheckIn DB persistence | `/checkin` accepts requests but saves nothing |
| ❌ | CheckIn model | No `CheckIn` SQLAlchemy model or migration yet |
| ❌ | Weekly pattern view | Needs persisted check-ins first |
| ❌ | Memory TTL scheduler | `purge_expired_memories()` exists but never called — needs scheduler + `retention` filter |
| ❌ | Privacy receipt (real data) | `build_privacy_receipt()` returns stub `stored=0, deleted=0` |
| ❌ | RAG pipeline | `rag_pipeline.py` is empty (scheduled for Phase 4) |
| ❌ | Multi-device sync | `public_key` column exists but no key exchange logic |
| ❌ | Blank Mode endpoint | Designed in `features.md`; not started |
| ❌ | "Do not remember" toggle | `remember_session` suppresses history; no session receipt yet |
| ❌ | Anti-dependency guardrails | Designed; not implemented in prompts yet |

### Frontend

| Status | Item | Notes |
|---|---|---|
| ❌ | Any frontend | Zero code — full 8-week roadmap in `ui-ux-masterplan.md` |
| ❌ | Client-side AES-GCM encryption | Required before Memory Vault privacy guarantee is real |
| ❌ | "Cloud AI used" label in UI | Must be shown per privacy architecture |
| ❌ | Privacy Center screen | Designed; not built |
| ❌ | Companion mode selector UI | Designed; not built |
| ❌ | Check-in UI | Designed; not built |
| ❌ | Streaming chat UI (SSE) | Backend ready; frontend not started |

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
