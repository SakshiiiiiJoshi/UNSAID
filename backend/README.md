# UNSAID Backend

Privacy-first mental wellness companion API built with Python, FastAPI, async SQLAlchemy, 6-layer Safety Routing, Emotional Context Engine (ECE), local CPU RAG (`BAAI/bge-m3`), and zero-budget LLM providers.

## Tech Stack
- **Framework**: FastAPI (async Python 3)
- **Database**: PostgreSQL (`asyncpg`) + Alembic migrations (`aiosqlite` in-memory for standard tests)
- **Security & Auth**: JWT Bearer auth (`HS256`), `bcrypt` password hashing, redacting JSON logging (`app/core/logging.py`)
- **AI / LLM Providers**: `Gemini`, `Groq`, `NVIDIA NIM`, and local `Ollama` (`qwen2.5:3b` on `127.0.0.1:11434`) — zero silent cross-cloud fallback; deterministic safe responses on unavailability
- **RAG & Knowledge**: `sentence-transformers` + CPU PyTorch (`BAAI/bge-m3`, 1024-d) + NumPy cosine similarity + `.npz`/JSON index cache

## Implemented Endpoints (`/api/v1`)
- **`/api/v1/users/*`**: Registration (`POST /register`), login (`POST /login`), profile (`GET /me`), preferences (`PATCH /me/preferences` including `checkin_tracking_enabled`).
- **`/api/v1/chat/` & `/api/v1/chat/stream`**: ECE + 6-layer Safety + RAG + configured LLM + output safety validation + explicit `selected_memories` with mandatory `memory_consent_acknowledged`.
- **`POST /api/v1/chat/session/discard`**: Records explicit session discard on the non-content Privacy Receipt ledger.
- **`GET /api/v1/chat/help-now`**: Auth-free, LLM-free crisis grounding and regional helpline endpoint.
- **`GET/POST /api/v1/chat/blank`**: Low-cognitive-load Blank Mode expression toolkit.
- **`/api/v1/chat/checkin` & `/checkin/patterns`**: Non-diagnostic check-ins & weekly Pattern Weather (`ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false` by default).
- **`POST /api/v1/chat/rehearsal`**: Conversation Gym simulation, coach pause, and locus-of-control framing.
- **`/api/v1/memory/*`**: Encrypted Memory Vault CRUD (server holds Base64 ciphertext envelopes only, never keys), 7-day TTL purge (`POST /purge-expired`), `crypto_deleted` receipt tracking, aggregated 24h `PrivacyReceipt` (`GET /receipt/latest`), and non-content audit log (`GET /receipt/log`).

*(Full contracts: [docs/frontend-api-integration.md](./docs/frontend-api-integration.md) and [docs/openapi.json](./docs/openapi.json))*

---

## Commands by Task (Fish & Bash)

### 1. Setup & Database Migrations
```fish
cd ~/Projects/UNSAID/backend
python -m venv venv
source venv/bin/activate.fish     # bash: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Run Alembic migrations against configured DATABASE_URL
venv/bin/alembic upgrade head
```

### 2. Start Backend API Server
```fish
cd ~/Projects/UNSAID/backend
venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# Swagger UI: http://127.0.0.1:8000/docs
```

### 3. Run Automated Tests
```fish
cd ~/Projects/UNSAID/backend

# Full standard suite (async SQLite, mocked LLM/embeddings, zero API spend)
venv/bin/pytest -v

# Phase 7 privacy, ownership, consent & crypto-delete security suite
venv/bin/pytest app/tests/test_phase7_privacy_security.py -v

# PostgreSQL integration tests (requires local dev Postgres running)
RUN_POSTGRES_TESTS=1 venv/bin/pytest app/tests/test_postgres_integration.py -v

# Optional live Ollama local test (requires Ollama serving qwen2.5:3b)
RUN_LIVE_OLLAMA=1 venv/bin/pytest app/tests/test_ollama_live.py -v
```

### 4. Local RAG Experiments & Multilingual Evaluation
```fish
cd ~/Projects/UNSAID/backend
venv/bin/python -m experiments.similarity_demo
venv/bin/python -m experiments.semantic_search_demo
venv/bin/python -m experiments.rag_demo
venv/bin/python -m evaluation.evaluate_retrieval
```
