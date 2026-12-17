# UNSAID Backend — Frontend API Integration Guide

> **OpenAPI Spec:** [openapi.json](./openapi.json) (also live at `GET /openapi.json` and Swagger UI `GET /docs`)  
> **Base URL (Local):** `http://localhost:8000`  
> **API Prefix:** `/api/v1`

---

## 1. Authentication & Security

- **Scheme:** OAuth2 Bearer JWT (`Authorization: Bearer <access_token>`), `HS256`, default 15-minute expiry.
- **Public Endpoints (No JWT required):**
  - `GET /health`
  - `POST /api/v1/users/register` (`201`, returns `UserOut`; `409` if duplicate username)
  - `POST /api/v1/users/login` (`200`, returns `Token`; `401` on invalid credentials or inactive account)
  - `GET /api/v1/chat/help-now` (`200`, returns `HelpNowResponse`; **LLM-free, auth-free crisis surface**)
- **Protected Endpoints:** All other `/api/v1/users/*`, `/api/v1/chat/*`, and `/api/v1/memory/*` endpoints require a valid JWT for an active user (`is_active == true`), returning `401 Unauthorized` otherwise.

---

## 2. CORS & Request Headers

- **Default allowed origins (`BACKEND_CORS_ORIGINS`):**
  - `http://localhost:3000`, `http://127.0.0.1:3000`
  - `http://localhost:5173`, `http://127.0.0.1:5173`
  - `http://localhost:8000`
- **Correlation Header:** Every response includes `X-Request-ID` (echoes client-supplied `X-Request-ID` or generates a UUID).
- **Error Response Format:**
  - Validation errors (`422 Unprocessable Entity`): FastAPI standard `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`
  - Application/Auth/NotFound errors (`401`, `404`, `409`): `{"detail": "<human-readable reason>"}`

---

## 3. Endpoint Contracts

### Users & Preferences
| Method | Path | Auth | Status Codes | Body / Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/users/register` | Public | `201`, `409`, `422` | `UserCreate` -> `UserOut` |
| `POST` | `/api/v1/users/login` | Public | `200`, `401`, `422` | `UserLogin` -> `Token` |
| `GET` | `/api/v1/users/me` | JWT | `200`, `401` | Returns `UserOut` |
| `PATCH` | `/api/v1/users/me/preferences` | JWT | `200`, `401`, `422` | `UserPreferencesUpdate` (`checkin_tracking_enabled`) |

### Companion Chat, Streaming, Blank Mode, Check-ins & Conversation Gym
| Method | Path | Auth | Status Codes | Body / Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/chat/` | JWT | `200`, `401`, `422` | `ChatRequest` -> `ChatResponse` (includes `mode_used`, `safety`, `emotional_context`, `support_strategy`, `help_now`, `provider_used`, `inference_location`, `fallback_used`, `retrieved_knowledge_ids`, `usage`, `privacy_receipt`) |
| `POST` | `/api/v1/chat/stream` | JWT | `200`, `401`, `422` | `ChatRequest` -> `text/event-stream` SSE (`data: <line>\n\n`, terminating with `data: [DONE]\n\n`) |
| `GET` | `/api/v1/chat/help-now` | Public | `200`, `422` | Optional `?region=IN\|GLOBAL` -> `HelpNowResponse` (`requires_llm: false`) |
| `GET` | `/api/v1/chat/blank` | JWT | `200`, `401`, `422` | Low-cognitive-load starter deck (`BlankModeResponse`) |
| `POST` | `/api/v1/chat/blank` | JWT | `200`, `401`, `422` | `BlankModeRequest` (`one_question`, `say_it_for_me`, `give_options`, `body_first`, `stay_with_me`) |
| `POST` | `/api/v1/chat/checkin` | JWT | `200`, `401`, `422` | `CheckInRequest` -> `CheckInResponse` (`persisted=false` when `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false` or tracking opted out; returns `help_now` if `safety == "unsafe"`) |
| `GET` | `/api/v1/chat/checkin` | JWT | `200`, `401`, `422` | List stored check-ins (`skip`, `limit`) |
| `GET` | `/api/v1/chat/checkin/patterns` | JWT | `200`, `401`, `422` | Non-diagnostic 7-day pattern cards (`?days=7`) |
| `DELETE` | `/api/v1/chat/checkin/{checkin_id}` | JWT | `204`, `401`, `404` | Delete single check-in |
| `DELETE` | `/api/v1/chat/checkin` | JWT | `200`, `401` | Delete all check-in history (`{"deleted": N}`) |
| `POST` | `/api/v1/chat/rehearsal` | JWT | `200`, `401`, `422` | Conversation Gym (`RehearsalSetup` -> `RehearsalResponse`, multi-turn + `coach_pause` + `export_phrasing`) |

### Memory Vault & Privacy Receipts
| Method | Path | Auth | Status Codes | Body / Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/memory/` | JWT | `201`, `401`, `422` | `MemoryCreate` (`encrypted_data` Base64 format check, `retention`: `7_days` \| `until_delete` \| `vault`) |
| `GET` | `/api/v1/memory/` | JWT | `200`, `401`, `422` | List user's vault records (`skip`, `limit`) |
| `GET` | `/api/v1/memory/{memory_id}` | JWT | `200`, `401`, `404` | Fetch single vault record |
| `PATCH` | `/api/v1/memory/{memory_id}` | JWT | `200`, `401`, `404`, `422` | Update ciphertext/category/retention |
| `DELETE` | `/api/v1/memory/{memory_id}` | JWT | `204`, `401`, `404` | Delete single vault record |
| `DELETE` | `/api/v1/memory/` | JWT | `200`, `401` | Clear entire user vault (`{"deleted": N}`) |
| `POST` | `/api/v1/memory/purge-expired` | JWT | `200`, `401` | Trigger `7_days` TTL purge (`{"purged_count": N}`) |
| `GET` | `/api/v1/memory/receipt/latest` | JWT | `200`, `401`, `422` | Aggregated `PrivacyReceipt` (`?window_hours=24`) |
| `GET` | `/api/v1/memory/receipt/log` | JWT | `200`, `401`, `422` | Non-content `PrivacyEventOut` ledger (`?limit=50`) |

---

## 4. Streaming Format (`POST /api/v1/chat/stream`)

FastAPI returns `text/event-stream` (`Cache-Control: no-cache`, `X-Accel-Buffering: no`).
Each sentence/clause is safety-validated before emission; multi-line segments emit consecutive `data:` lines per SSE spec:
```text
data: I hear how heavy that feels right now.

data: Take one slow breath—no rush to explain everything.

data: [DONE]
```
*(Because `fetch()` supports `POST` + `Authorization` headers while native `EventSource` only supports `GET`, the frontend should consume `/api/v1/chat/stream` via `fetch()` + `ReadableStream`.)*

---

## 5. Privacy & Encryption Reality Notice (Important for Phase 5)

- **E2EE is NOT yet active:** The backend currently validates `MemoryCreate.encrypted_data` for **Base64 format only** (not cryptographic validity). True end-to-end encryption requires Phase 5 **client-side WebCrypto AES-GCM-256** encryption before upload.
- **Plaintext Check-in Persistence Disabled by Default:** `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false` prevents saving plaintext `mind`/`body`/`need`/`safety`/`note` rows until client-side encryption or explicit encrypted check-in schemas are built.
- **Cloud AI Notice:** When `inference_location == "cloud"` (`gemini`, `groq`, `nvidia`), the frontend **must** display a clear *"Cloud AI used for this reply"* indicator (versus *"On-device"* for `ollama` or *"Local fallback"* for `deterministic_safe`).
- **Draft Knowledge Excluded:** All 24 cards in `support_skills.json` remain `draft` (`retrieved_knowledge_ids` is `[]` in normal operation until qualified human review promotes cards to `approved`).
