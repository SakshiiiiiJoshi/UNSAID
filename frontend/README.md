# UNSAID Frontend — Phase 5, Phase 6 & Phase 7 Web Application

Dark-first emotionally adaptive sanctuary UI built with **Next.js App Router (JavaScript only)**, **Tailwind CSS v4**, **shadcn/ui** Radix primitives, **Motion**, **Web Crypto API (AES-GCM-256)**, and **pnpm**.

## Design & Privacy Guarantees

- **Obsidian Sanctuary Design System:** Centralized CSS variables & Tailwind `@theme` tokens (`#121216` canvas, `#22202B` elevated surface, `#B7A2E8` lavender, `#B5C9A7` sage, `#D6A99B` rose clay, `#F0EBE7` primary text, `#AAA5B2` secondary text), hairline dividers, atmospheric lighting, subtle SVG grain texture, and locally hosted **Cormorant Garamond** + **Manrope** (`@fontsource`, zero Google Fonts tracking).
- **Artistic Sanctuary Anchors:** Quiet Room orbital hero flanked by hairline editorial doorways and the image-led **Soundscapes** section (`Midnight Rain`, `Tranquil Pines`, `Warm Clay Dusk`) backed by local assets in `public/images/soundscapes/` and offline Web Audio synthesis.
- **Zero `localStorage` Usage:** Active chat/rehearsal turns live only in React state memory and vanish on discard/close. Tab JWT tokens use `sessionStorage` only.
- **Client-Side AES-GCM-256 Vault (`src/lib/vault-crypto.js`):** Text and category tags are encrypted client-side with per-item random 256-bit DEKs, fresh 12-byte nonces, bound AAD, and a PBKDF2-SHA256 (`210,000` iterations) wrapped IndexedDB keyring + exportable 256-bit Recovery Key.
- **Honest Inference Boundary:** Vault storage is E2EE on-device, whereas **Cloud AI chat inference** (Gemini, Groq, NVIDIA) transmits session prompts and any *explicitly consented* Vault excerpts as plaintext over TLS to that provider; only localhost Ollama stays on-device.

## Implemented Routes

| Route | Phase / Purpose | Key Capabilities | Backend Endpoints |
|---|---|---|---|
| `/` | Phase 6.1 · Quiet Room & Companion Chat | `AmbientOrb`, `AtmosphereBar` + tone intensity `1-5`, temporary session by default, SSE streaming toggle, explicit Vault memory picker + cloud disclosure, Privacy Receipt card | `POST /api/v1/chat/`, `POST /chat/stream`, `POST /chat/session/discard` |
| `/blank` | Phase 6.2 · Blank Mode | Feeling/sensation chips, one question at a time, editable expression draft, skip/restart/discard, direct transition into Companion Chat (`/?prefill=...`) | `GET/POST /api/v1/chat/blank` |
| `/gym` | Phase 6.3 · Conversation Gym | Scenario presets, custom role/goal, difficulty `1-5`, live rehearsal transcript, optional coaching & phrasing cards, retry/exit | `POST /api/v1/chat/rehearsal` |
| `/check-in` | Phase 6.4 · Check-in & Pattern Weather | Mind/body/intensity/need/safety snapshot, explicit per-submit save permission checkbox (OFF by default), non-diagnostic Pattern Weather bars & cards | `POST/GET/DELETE /api/v1/chat/checkin`, `GET /checkin/patterns` |
| `/vault` | Phase 6.5 & 7 · Encrypted Memory Vault | Setup/Unlock/Lock/Recover 256-bit AES-GCM Vault, copyable Recovery Key, selective delete vs scoped **Crypto-Delete** vs full master wipe, 7-day purge, live 24h Privacy Receipt & audit log | `/api/v1/memory/*`, `/receipt/latest`, `/receipt/log` |
| `/help-now` | Always-Accessible Crisis Flow | Zero-motion grounding steps & regional crisis helplines (global header/footer modal + dedicated route) | `GET /api/v1/chat/help-now` + offline fallback |
| `/onboarding` | Privacy-Aware Onboarding | 3-step transparent consent & local/cloud AI briefing | Session preference |
| `/settings` | Comfort & Consent Controls | Reduce Motion switch, default atmosphere, provider selector, `checkin_tracking_enabled` | `PATCH /api/v1/users/me/preferences` |
| `/auth` | Registration & Sign In | Accessible forms, blur/submit validation, reveal warning, JWT session setup | `/api/v1/users/register`, `/login`, `/me` |

---

## Commands by Task

```fish
# First-time setup (inside UNSAID/frontend)
cp .env.example .env.local
pnpm install

# Start development server (connects to backend at NEXT_PUBLIC_API_BASE_URL, default http://localhost:8000)
pnpm --dir ~/Projects/UNSAID/frontend dev

# Run all frontend tests (Tokens, API client, SSE stream, Web Crypto AES-GCM, static privacy guard)
pnpm --dir ~/Projects/UNSAID/frontend test

# Run ESLint check (JavaScript + React Hooks + jsx-a11y + Next core-web-vitals)
pnpm --dir ~/Projects/UNSAID/frontend lint

# Build production bundle (works 100% offline)
pnpm --dir ~/Projects/UNSAID/frontend build

# Serve built production bundle on http://localhost:3000
pnpm --dir ~/Projects/UNSAID/frontend start
```
