# UNSAID — Phase 7 Privacy, Threat Model, and Encryption Architecture

> **Status:** Implemented for Phase 6 & Phase 7 (client-side Web Crypto AES-GCM-256 for Memory Vault + observed privacy receipts + explicit cloud-plaintext disclosure).
> **Honest Scope:** Memory Vault records are encrypted client-side before upload. **Cloud AI chat inference** (Gemini, Groq, NVIDIA NIM) is **not** end-to-end encrypted — prompts and any user-selected memory context are decrypted locally and sent over TLS to the backend and selected cloud LLM provider unless using local Ollama. UNSAID does **not** claim clinical, HIPAA, SOC 2, or DPDP legal certification.

---

## 1. Threat Model

| # | Threat Vector | Impact if Mitigated Poorly | UNSAID Control & Architectural Response | Residual Risk / Honest Limitation |
|---|---|---|---|---|
| 1 | **Server Compromise** (PostgreSQL DB dump or API host read) | Attacker reads stored personal notes/memories | Client encrypts Memory Vault notes & category tags using **Web Crypto AES-GCM-256** (`vault-crypto.js`) before `POST /api/v1/memory/`. Backend receives only Base64 ciphertext envelopes and never stores Vault passphrases or DEKs. | Metadata (`owner_id`, `retention`, timestamps, `PrivacyEvent` counts) remains visible on the server. Plaintext check-in storage defaults to `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=false`. |
| 2 | **Unauthorized Access / IDOR** (Another user guesses `memory_id` or calls without auth) | Cross-user data leakage or unauthorized deletion | Every protected endpoint depends on `get_current_user` JWT verification (`401` on invalid/missing token). All `Memory` & `CheckIn` queries scope `WHERE id == ... AND owner_id == current_user.id` (`404` on mismatch). | Bearer JWT compromised from an unlocked browser session acts as that user until expiration (`15` min default). |
| 3 | **Cross-Site Scripting (XSS)** | Malicious JS reads in-memory keys or DOM plaintext while Vault is unlocked | No `localStorage` usage; zero third-party analytics SDKs; React automatic escaping (no `dangerouslySetInnerHTML`); Vault remains **locked** on reload until unlocked in memory; optional wrapped keyring avoids storing raw keys in clear storage. | **Honest limitation:** If an attacker achieves XSS in the same origin *while the Vault is unlocked in memory*, they can access unlocked `CryptoKey`s and rendered DOM text. Production deployment requires strict HTTP `Content-Security-Policy` headers and HttpOnly cookie review. |
| 4 | **Lost or Stolen Device** | Unattended device holds unlocked browser session or cached keyring | Locking Vault clears in-memory master/item `CryptoKey`s immediately. Tab `sessionStorage` JWT is non-persistent across closed windows/devices. Passphrase wraps device keyring via `PBKDF2-SHA256` (`210,000` iterations). | If a browser tab stays open and unlocked on an unlocked OS account, physical access exposes that open session. OS disk encryption + auto-lock remain necessary. |
| 5 | **Key Loss** (Forgotten passphrase / cleared browser IndexedDB) | Permanent inability to decrypt Vault records | Vault setup generates an explicit 256-bit **Recovery Key** (`xxxx-xxxx-...`) wrapped over the Master Key so the user can export/save it offline and restore access after local keyring loss. | **Zero server escrow:** Losing *both* the wrapped keyring/passphrase and the exported Recovery Key permanently renders all Vault ciphertext unrecoverable. |
| 6 | **Database Backups & Deletion Lag** | Deleted DB rows linger inside snapshots/WAL archives | Supports **server deletion** (`DELETE /api/v1/memory/{id}` / `DELETE /api/v1/memory/`), **7-day TTL purge** (`purge_expired_memories`), AND **scoped cryptographic deletion** (destroying the per-item DEK in local Vault keyring or destroying the Vault Master Key). | **Honest distinction:** Server `DELETE` immediately removes live PostgreSQL rows, **not** prior filesystem backups until snapshot rotation. **Crypto-delete** renders ciphertext in old backups undecryptable once keys are destroyed on *every* device holding a copy. |
| 7 | **Third-Party Cloud AI Providers** | Prompts or attached memories sent outside localhost | Local `ollama` (`http://127.0.0.1:11434`) keeps prompts off the internet. When a cloud provider (`gemini`, `groq`, `nvidia`) is active, UNSAID never silently falls back across cloud providers and requires explicit consent before attaching Vault memories to a chat turn, flagging `shared_externally: true` on the Privacy Receipt. | Once plaintext prompts or selected memories are transmitted to Gemini, Groq, or NVIDIA APIs for inference, those vendors handle the in-flight request according to their own API privacy policies. |

---

## 2. Cryptographic Specification (`v1-aes-gcm`)

1. **Key Hierarchy (Client-Side Only — Never Sent to Backend):**
   - **Passphrase KEK (Key-Encryption Key):** Derived in-browser via `PBKDF2` (`SHA-256`, `210,000` iterations, random 16-byte `salt`) from user passphrase -> `256-bit AES-GCM` wrapping key.
   - **Vault Master Key (`masterKey`):** Cryptographically random `256-bit` (`32` bytes via `crypto.getRandomValues`) AES-GCM key. Can be backed up by exporting an authenticated recovery bundle or raw 256-bit Recovery Key displayed once at setup.
   - **Per-Item Scoped DEKs (`itemKeys[keyId]`):** Each saved Vault memory generates its own random `256-bit AES-GCM` key (`keyId` UUID/hex). All item DEKs are held inside the local wrapped Vault Keyring (encrypted by `masterKey`), stored in `IndexedDB` (or in-memory during ephemeral test sessions).
   - **Scoped Destruction:** Deleting an item with **Crypto-Delete** removes `keyId` from the local keyring, re-wraps the keyring, and sends `DELETE /api/v1/memory/{id}` (`{ memory_id, crypto_deleted: true }`). Full Vault wipe wipes the keyring and Master Key cleanly.
2. **Authenticated Encryption & Additional Authenticated Data (AAD):**
   - Cipher: `AES-GCM` (`256-bit` key, `96-bit` / `12-byte` unique CSPRNG `iv` per encryption call, `128-bit` authentication tag).
   - AAD string bound at encrypt & verified at decrypt:
     ```text
     unsaid:v1:user:<user_id>:scope:<memory|category>:retention:<7_days|until_delete|vault>:key:<keyId>
     ```
   - Any modification to `iv`, `ct`, `keyId`, `retention`, `scope`, or `user_id` invalidates the GCM tag and throws a verification error (`OperationError`).
3. **Wire Envelope:**
   - Serialized UTF-8 JSON `{ v: 1, alg: "AES-GCM-256", keyId, iv, ct, aadMeta }` Base64-encoded inside `MemoryCreate.encrypted_data` and `encrypted_category`.
   - Server stores/returns only the Base64 string and validates Base64 syntax + non-plaintext JSON sanity checks without inspecting plaintext.

---

## 3. Deletion Model Comparison

| Mechanism | Live DB Row | Prior DB Backups | Recovery Possible? | Notes |
|---|---|---|---|---|
| **Server Delete** (`DELETE /api/v1/memory/{id}`) | Removed immediately | Present until backup rotation | Only from backups if key still exists | Suitable for routine cleanup when key stays active |
| **TTL Expiration** (`retention = "7_days"`) | Auto-purged by background scheduler | Present until backup rotation | Only until purged + backups rotated | Logged as `memory_auto_expired` event |
| **Scoped Crypto-Delete** (Destroy item DEK + server `DELETE`) | Removed immediately | Present until backup rotation, **undecryptable** | **No** (if keyring snapshot not backed up elsewhere) | Recommended for single sensitive entries |
| **Master Crypto-Delete** (Destroy keyring + `DELETE /api/v1/memory/`) | All rows removed | Undecryptable ciphertext | **No** (unless user kept offline Recovery Key + backup) | Destroyed recovery phrase is permanently unrecoverable |

---

## 4. Honest Limitations & Production Blockers Before Public Release

1. **No Compliance Certification Claimed:** Neither DPDP Act (India) nor healthcare regulations are legally certified by this codebase.
2. **Plaintext Check-in Persistence Off by Default:** Server `ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE` stays `false` until encrypted check-in payloads or explicit deployment policy approval are finalized.
3. **SSE Streaming Content Privacy:** `/api/v1/chat/stream` performs incremental safety validation server-side before yielding `data:` chunks; active cloud chats remain unencrypted against the chosen LLM provider.
4. **Secret Management:** Production deployment must override `.env` `SECRET_KEY` and serve strictly over HTTPS with strict `Content-Security-Policy` and `HSTS`.
