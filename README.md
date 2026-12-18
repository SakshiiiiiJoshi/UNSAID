# UNSAID

> A privacy-first, emotionally adaptive mental wellness companion with client-side encrypted Memory Vault, Companion Chat, Blank Mode, Conversation Gym, and Pattern Weather.

**North-star principle:** Support emotional expression and real-world agency — without pretending an AI is a licensed therapist or turning feelings into streak scores.

---

## Project Structure

```text
UNSAID/
├── README.md                          ← Root Start-to-End Runbook (You are here)
├── DEVLOG.md                          ← Phase 0–7 build & verification log
├── scripts/                           ← Fish demo workflow (backend, tunnel, check, stop)
├── docs/
│   └── PRIVACY_AND_ENCRYPTION.md      ← Phase 7 Threat Model, AES-GCM spec & honest limits
├── design/                            ← Architecture, modes, UI/UX, features, safety, privacy
├── frontend/                          ← Next.js App Router (JavaScript), Tailwind, shadcn UI
│   ├── src/app/                       ← Quiet Room Chat, Blank Mode, Gym, Check-in/Weather, Vault
│   ├── src/lib/vault-crypto.js        ← Web Crypto API AES-GCM-256 + PBKDF2 + AAD + Recovery Key
│   ├── tests/                         ← Node unit, SSE streaming, privacy guard & crypto tests
│   └── README.md                      ← Frontend-specific commands & route guide
└── backend/                           ← FastAPI, async SQLAlchemy, ECE, 6-layer Safety, RAG
    ├── app/knowledge/                 ← Non-clinical Support Skill Library (draft governance)
    ├── app/services/providers/        ← Gemini, Groq, NVIDIA NIM, local Ollama (qwen2.5:3b)
    ├── app/services/rag/              ← CPU BGE-M3 embeddings, loader, NumPy retriever, cache
    ├── docs/                          ← Exported openapi.json & frontend-api-integration.md
    ├── evaluation/                    ← 100-query EN/HI/MR/Hinglish retrieval benchmark
    ├── experiments/                   ← Similarity, semantic search & RAG demos
    └── README.md                      ← Backend API, database, RAG & testing runbook
```

---

## Complete Start-to-End Task Commands (Arch Linux / Fish Shell)

*(If using `bash`/`zsh`, replace `source venv/bin/activate.fish` with `source venv/bin/activate`.)*

### 1. First-Time Environment Setup
```fish
# Backend Python environment (from UNSAID/backend)
cd ~/Projects/UNSAID/backend
python -m venv venv
source venv/bin/activate.fish
pip install -r requirements.txt
cp .env.example .env

# Frontend Node packages (from UNSAID/frontend)
cd ~/Projects/UNSAID/frontend
cp .env.example .env.local
pnpm install
```

### 2. Local AI & Database Preparation (Zero-Budget)
```fish
# Start local PostgreSQL & verify/apply migrations
sudo systemctl start postgresql
cd ~/Projects/UNSAID/backend
source venv/bin/activate.fish
alembic upgrade head

# (Optional) Start local Ollama inference (localhost-only, qwen2.5:3b)
ollama serve
ollama pull qwen2.5:3b
```

### 3. Run the Full Stack Locally (Two Terminals)
```fish
# Terminal 1 — Start FastAPI Backend (http://localhost:8000, Swagger at /docs)
cd ~/Projects/UNSAID/backend
source venv/bin/activate.fish
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Start Next.js Frontend (http://localhost:3000)
cd ~/Projects/UNSAID/frontend
pnpm dev
```

### 4. Task-Specific Verification & Testing Commands
```fish
# Run standard Backend automated test suite (uses async SQLite, zero API spend)
cd ~/Projects/UNSAID/backend && venv/bin/pytest -v

# Run Phase 7 Security, Consent, Ownership & Crypto-Delete backend tests
cd ~/Projects/UNSAID/backend && venv/bin/pytest app/tests/test_phase7_privacy_security.py -v

# Run PostgreSQL integration tests (requires local dev Postgres running & seeded schema)
cd ~/Projects/UNSAID/backend && RUN_POSTGRES_TESTS=1 venv/bin/pytest app/tests/test_postgres_integration.py -v

# Run Frontend Unit, SSE Stream, Web Crypto AES-GCM & Privacy Guard tests
pnpm --dir ~/Projects/UNSAID/frontend test

# Run Frontend ESLint & Production Build check
pnpm --dir ~/Projects/UNSAID/frontend lint
pnpm --dir ~/Projects/UNSAID/frontend build

# Run optional Live Ollama inference integration test
cd ~/Projects/UNSAID/backend && RUN_LIVE_OLLAMA=1 venv/bin/pytest app/tests/test_ollama_live.py -v

# Run RAG Similarity Demo & Multilingual Benchmark (explicitly isolated draft cards)
cd ~/Projects/UNSAID/backend && venv/bin/python -m experiments.rag_demo
cd ~/Projects/UNSAID/backend && venv/bin/python -m evaluation.evaluate_retrieval

# Run 64-scenario Conversational Intelligence Evaluation & optional live Ollama benchmark
cd ~/Projects/UNSAID/backend && venv/bin/python -m evaluation.evaluate_conversations
cd ~/Projects/UNSAID/backend && venv/bin/python -m evaluation.evaluate_conversations --live-ollama --models gemma3:4b qwen2.5:3b --presets balanced_natural
```

### 5. Live Demo Deployment (Vercel Frontend + Local Backend via Cloudflare Quick Tunnel)

- **Architecture:** Vercel serves the Next.js frontend (`https://unsaid-quiet.vercel.app`) and proxies `/api/v1/*` and `/health` server-side via Next.js `rewrites()` (`BACKEND_INTERNAL_URL` in [frontend/next.config.mjs](./frontend/next.config.mjs)) to an ephemeral Cloudflare Quick Tunnel (`https://<random>.trycloudflare.com` -> `http://127.0.0.1:8000`). Remote browsers never connect to `localhost:8000`, and PostgreSQL (`5432`) and Ollama (`11434`) remain bound strictly to localhost.
- **Fish Demo Workflow (`scripts/`):**
  ```fish
  # Start FastAPI on 127.0.0.1:8000 (checks Postgres 5432 & Ollama 11434)
  ./scripts/start-backend.fish

  # Start ephemeral Cloudflare Quick Tunnel (prints new URL & Vercel update command)
  ./scripts/start-tunnel.fish

  # Verify Postgres, Ollama, local FastAPI, and live tunnel /health
  ./scripts/check-services.fish

  # Safely stop only script-started Cloudflared & FastAPI processes
  ./scripts/stop-demo.fish
  ```
- **Vercel Environment Setup (Never expose `SECRET_KEY` or LLM keys to client JS):**
  ```fish
  # Set private Next.js rewrite destination & lock SSE off over temporary Quick Tunnels
  printf '%s' 'https://<ACTUAL-TUNNEL>.trycloudflare.com' | pnpx vercel env add BACKEND_INTERNAL_URL production --cwd frontend --force
  printf 'true' | pnpx vercel env add NEXT_PUBLIC_DISABLE_SSE production --cwd frontend --force
  pnpx vercel deploy frontend --prod --yes
  ```
- **DNS Troubleshooting (`trycloudflare.com`):** Quick Tunnel hostnames are ephemeral and removed as soon as `cloudflared` stops. Always confirm `pgrep -af '[c]loudflared'` and `ss -ltnp | grep 8000` are active, wait a few seconds after tunnel creation, and verify both `getent hosts <host>` and `curl -i https://<host>/health`.
- **Streaming Limitation & Precautions:** Cloudflare Quick Tunnels can buffer or drop `text/event-stream` (SSE). Setting `NEXT_PUBLIC_DISABLE_SSE=true` locks chat to Standard safety-validated JSON (`POST /api/v1/chat/`), and UNSAID also automatically falls back once to `/api/v1/chat/` if an SSE stream fails before outputting chunks. Treat Quick Tunnels strictly as temporary development demos—never store secrets in git, keep strong `SECRET_KEY` + rate limiting (`AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE=30`, `LLM_RATE_LIMIT_REQUESTS_PER_MINUTE=20`), and keep `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false` until client-side encryption covers check-ins.

---

## Documentation Links

- [Backend Runbook](./backend/README.md) · [Knowledge Library Governance](./backend/app/knowledge/README.md)
- [Frontend Guide](./frontend/README.md) · [Frontend API Contract](./backend/docs/frontend-api-integration.md)
- [Phase 7 Threat Model & Encryption Spec](./docs/PRIVACY_AND_ENCRYPTION.md)
- [Architecture Blueprint](./design/blueprint.md) · [Modes](./design/modes.md) · [Safety](./design/safety.md) · [Privacy](./design/privacy.md) · [UI/UX Masterplan](./design/ui-ux-masterplan.md)
