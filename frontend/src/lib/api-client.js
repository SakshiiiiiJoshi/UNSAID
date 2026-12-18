/**
 * UNSAID Typed JSDoc API Client
 *
 * Security & Privacy Rules:
 * - Never embeds or accepts LLM API keys on the client.
 * - Never writes conversations or memory payloads to localStorage.
 * - Token is held in memory (with optional sessionStorage fallback via auth-context).
 */

const DEFAULT_API_BASE = "http://127.0.0.1:8000";

export function getApiBaseUrl() {
  if (typeof process !== "undefined" && process.env?.NEXT_PUBLIC_API_BASE_URL) {
    return process.env.NEXT_PUBLIC_API_BASE_URL.replace(/\/+$/, "");
  }
  if (typeof window !== "undefined") {
    // Route browser API requests via same-origin Next.js rewrites to avoid CORS & localhost IPv6 mismatches.
    return "";
  }
  return DEFAULT_API_BASE;
}

/**
 * Cloudflare Quick Tunnels and some serverless proxies buffer or drop SSE streams.
 * Setting NEXT_PUBLIC_DISABLE_SSE=true locks chat transport to standard safety-validated JSON.
 * @returns {boolean}
 */
export function isStreamingEnabledByConfig() {
  if (typeof process !== "undefined" && process.env?.NEXT_PUBLIC_DISABLE_SSE === "true") {
    return false;
  }
  return true;
}

/**
 * @typedef {Object} TokenResponse
 * @property {string} access_token
 * @property {string} token_type
 */

/**
 * @typedef {Object} UserOut
 * @property {string} id
 * @property {string} username
 * @property {boolean} checkin_tracking_enabled
 * @property {string} created_at
 * @property {boolean} is_active
 */

/**
 * @typedef {Object} SafetyClassification
 * @property {"low"|"elevated"|"urgent"} level
 * @property {string[]} triggered_flags
 * @property {string[]} risk_categories
 * @property {string|null} override_mode
 * @property {boolean} show_crisis_bridge
 * @property {boolean} is_uncertain
 * @property {boolean} medical_screen_needed
 * @property {boolean} prompt_injection_detected
 */

/**
 * @typedef {Object} CrisisResource
 * @property {string} name
 * @property {string} contact
 * @property {string} availability
 */

/**
 * @typedef {Object} HelpNowResponse
 * @property {string} region
 * @property {string} title
 * @property {string[]} grounding_steps
 * @property {CrisisResource[]} resources
 * @property {boolean} requires_llm
 * @property {string} disclaimer
 */

/**
 * @typedef {Object} ChatRequest
 * @property {string} message
 * @property {string} [mode]
 * @property {number} [tone_intensity]
 * @property {Array<{role: "user"|"assistant"|"system", content: string}>} [conversation_history]
 * @property {boolean} [remember_session]
 * @property {"gemini"|"groq"|"nvidia"|"ollama"|null} [provider]
 * @property {string|null} [explicit_support_need]
 * @property {string|null} [region]
 */

/**
 * @typedef {Object} ChatResponse
 * @property {string} reply
 * @property {string} mode_used
 * @property {SafetyClassification} safety
 * @property {Object|null} [emotional_context]
 * @property {string|null} [support_strategy]
 * @property {HelpNowResponse|null} [help_now]
 * @property {string} provider_used
 * @property {string|null} [model_used]
 * @property {"cloud"|"on_device"|"local_fallback"} inference_location
 * @property {boolean} fallback_used
 * @property {string[]} retrieved_knowledge_ids
 * @property {Object|null} [privacy_receipt]
 */

/**
 * @typedef {Object} CheckInRequest
 * @property {"heavy"|"restless"|"numb"|"okay"} mind
 * @property {"tight"|"shaky"|"nauseous"|"tired"|"okay"} body
 * @property {"comfort"|"clarity"|"action"|"company"|"space"} need
 * @property {"safe"|"unsure"|"unsafe"} safety
 * @property {string|null} [note]
 */

export class ApiError extends Error {
  /**
   * @param {string} message
   * @param {number} status
   * @param {boolean} [isOffline]
   */
  constructor(message, status, isOffline = false) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.isOffline = isOffline;
  }
}

/**
 * @param {string} path
 * @param {RequestInit & {token?: string|null, timeoutMs?: number}} [options]
 */
export async function apiRequest(path, options = {}) {
  const { token = null, timeoutMs = 20000, headers = {}, ...rest } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const requestHeaders = {
    "Content-Type": "application/json",
    ...headers,
  };
  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...rest,
      credentials: "include",
      headers: requestHeaders,
      signal: controller.signal,
    });
  } catch {
    clearTimeout(timer);
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    throw new ApiError(
      offline
        ? "You appear to be offline. Help Now and grounding tools remain available."
        : "Cannot reach UNSAID backend right now.",
      0,
      true
    );
  }
  clearTimeout(timer);

  if (response.status === 204) {
    return null;
  }

  let payload = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    payload = await response.json().catch(() => null);
  }

  if (!response.ok) {
    const detail =
      typeof payload?.detail === "string"
        ? payload.detail
        : Array.isArray(payload?.detail)
          ? payload.detail.map((item) => item.msg).join(", ")
          : `Request failed (${response.status})`;
    throw new ApiError(detail, response.status, false);
  }

  return payload;
}

/**
 * @param {string} username
 * @param {string} password
 * @returns {Promise<UserOut>}
 */
export function registerUser(username, password) {
  return apiRequest("/api/v1/users/register", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

/**
 * @param {string} username
 * @param {string} password
 * @returns {Promise<TokenResponse>}
 */
export function loginUser(username, password) {
  return apiRequest("/api/v1/users/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

/**
 * Clear persistent HttpOnly session cookie on server.
 * @returns {Promise<{logged_out: boolean}>}
 */
export function logoutUser() {
  return apiRequest("/api/v1/users/logout", {
    method: "POST",
  });
}

/**
 * @param {string} token
 * @returns {Promise<UserOut>}
 */
export function fetchCurrentUser(token) {
  return apiRequest("/api/v1/users/me", { method: "GET", token });
}

/**
 * @param {string} token
 * @param {{checkin_tracking_enabled?: boolean, preferred_mode?: string, tone_intensity?: number}} prefs
 * @returns {Promise<UserOut>}
 */
export function updateUserPreferences(token, prefs) {
  return apiRequest("/api/v1/users/me/preferences", {
    method: "PATCH",
    token,
    body: JSON.stringify(prefs),
  });
}

/**
 * @param {string|null} [region]
 * @returns {Promise<HelpNowResponse>}
 */
export function fetchHelpNow(region = "IN") {
  const qs = region ? `?region=${encodeURIComponent(region)}` : "";
  return apiRequest(`/api/v1/chat/help-now${qs}`, { method: "GET", timeoutMs: 8000 });
}

/**
 * @returns {Promise<{status: string, version: string}>}
 */
export function fetchHealth() {
  return apiRequest("/health", { method: "GET", timeoutMs: 5000 });
}

/**
 * @param {string} token
 * @param {ChatRequest} payload
 * @returns {Promise<ChatResponse>}
 */
export function sendChatMessage(token, payload) {
  return apiRequest("/api/v1/chat/", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
    timeoutMs: 95000,
  });
}

/**
 * @param {string} token
 * @param {CheckInRequest} payload
 */
export function submitCheckIn(token, payload) {
  return apiRequest("/api/v1/chat/checkin", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

/**
 * @param {string} token
 * @param {number} [days]
 */
export function fetchWeeklyPatterns(token, days = 7) {
  return apiRequest(`/api/v1/chat/checkin/patterns?days=${days}`, {
    method: "GET",
    token,
  });
}

/**
 * @param {string} token
 */
export function fetchBlankStarter(token) {
  return apiRequest("/api/v1/chat/blank", { method: "GET", token });
}

/**
 * @param {string} token
 * @param {Object} payload
 */
export function submitBlankAction(token, payload) {
  return apiRequest("/api/v1/chat/blank", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

/**
 * @param {string} token
 * @param {Object} payload
 */
export function submitRehearsal(token, payload) {
  return apiRequest("/api/v1/chat/rehearsal", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
    timeoutMs: 95000,
  });
}

/**
 * @param {string} token
 */
export function fetchMemories(token) {
  return apiRequest("/api/v1/memory/", { method: "GET", token });
}

/**
 * @param {string} token
 * @param {{encrypted_data: string, encrypted_category?: string|null, retention: "7_days"|"until_delete"|"vault"}} payload
 */
export function saveMemory(token, payload) {
  return apiRequest("/api/v1/memory/", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

/**
 * @param {string} token
 * @param {string} memoryId
 * @param {{encrypted_data?: string, encrypted_category?: string|null, retention?: "7_days"|"until_delete"|"vault"}} payload
 */
export function updateMemoryItem(token, memoryId, payload) {
  return apiRequest(`/api/v1/memory/${encodeURIComponent(memoryId)}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

/**
 * @param {string} token
 * @param {string} memoryId
 * @param {boolean} [cryptoDeleted]
 */
export function deleteMemoryItem(token, memoryId, cryptoDeleted = false) {
  const qs = cryptoDeleted ? "?crypto_deleted=true" : "";
  return apiRequest(`/api/v1/memory/${encodeURIComponent(memoryId)}${qs}`, {
    method: "DELETE",
    token,
    body: cryptoDeleted
      ? JSON.stringify({ memory_id: memoryId, crypto_deleted: true })
      : undefined,
  });
}

/**
 * @param {string} token
 * @param {boolean} [cryptoDeleted]
 */
export function clearAllVaultMemories(token, cryptoDeleted = false) {
  const qs = cryptoDeleted ? "?crypto_deleted=true" : "";
  return apiRequest(`/api/v1/memory/${qs}`, {
    method: "DELETE",
    token,
  });
}

/**
 * @param {string} token
 */
export function triggerPurgeExpiredMemories(token) {
  return apiRequest("/api/v1/memory/purge-expired", {
    method: "POST",
    token,
  });
}

/**
 * @param {string} token
 * @param {number} [windowHours]
 */
export function fetchLatestPrivacyReceipt(token, windowHours = 24) {
  return apiRequest(`/api/v1/memory/receipt/latest?window_hours=${windowHours}`, {
    method: "GET",
    token,
  });
}

/**
 * @param {string} token
 * @param {number} [limit]
 */
export function fetchPrivacyLog(token, limit = 50) {
  return apiRequest(`/api/v1/memory/receipt/log?limit=${limit}`, {
    method: "GET",
    token,
  });
}

/**
 * @param {string} token
 */
export function discardChatSession(token) {
  return apiRequest("/api/v1/chat/session/discard", {
    method: "POST",
    token,
  });
}

/**
 * @param {string} token
 * @param {number} [limit]
 */
export function fetchCheckIns(token, limit = 50) {
  return apiRequest(`/api/v1/chat/checkin?limit=${limit}`, {
    method: "GET",
    token,
  });
}

/**
 * @param {string} token
 * @param {string} checkinId
 */
export function deleteCheckIn(token, checkinId) {
  return apiRequest(`/api/v1/chat/checkin/${encodeURIComponent(checkinId)}`, {
    method: "DELETE",
    token,
  });
}

/**
 * @param {string} token
 */
export function clearCheckInHistory(token) {
  return apiRequest("/api/v1/chat/checkin", {
    method: "DELETE",
    token,
  });
}

/**
 * Consume Server-Sent Events stream from POST /api/v1/chat/stream via fetch ReadableStream.
 * @param {string} token
 * @param {Object} payload
 * @param {{onChunk: (chunk: string) => void, signal?: AbortSignal}} handlers
 * @returns {Promise<string>}
 */
export async function streamChatMessage(token, payload, { onChunk, signal } = {}) {
  let response;
  const streamHeaders = {
    "Content-Type": "application/json",
  };
  if (token) {
    streamHeaders.Authorization = `Bearer ${token}`;
  }
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/chat/stream`, {
      method: "POST",
      credentials: "include",
      headers: streamHeaders,
      body: JSON.stringify(payload),
      signal,
    });
  } catch {
    throw new ApiError("Cannot reach UNSAID streaming endpoint right now.", 0, true);
  }

  if (!response.ok) {
    throw new ApiError(`Streaming failed (${response.status})`, response.status, false);
  }

  if (!response.body || typeof response.body.getReader !== "function") {
    const text = await response.text();
    if (onChunk) onChunk(text);
    return text;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let fullText = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const events = buffer.split("\n\n");
    buffer = events.pop() || "";

    for (const evt of events) {
      const lines = evt
        .split("\n")
        .filter((l) => l.startsWith("data:"))
        .map((l) => l.slice(5).trimStart());
      const content = lines.join("\n");
      if (!content || content === "[DONE]") continue;
      fullText += content;
      if (onChunk) onChunk(content);
    }
  }

  return fullText;
}
