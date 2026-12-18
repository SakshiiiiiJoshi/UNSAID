import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  COMPANION_MODES,
  OFFLINE_HELP_NOW_FALLBACK,
  PASTEL_THEME_TOKENS,
  THEME_TOKENS,
} from "../src/lib/tokens.js";
import {
  ApiError,
  fetchCurrentUser,
  fetchHelpNow,
  getApiBaseUrl,
  isStreamingEnabledByConfig,
  loginUser,
  sendChatMessage,
  streamChatMessage,
} from "../src/lib/api-client.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SRC_DIR = path.resolve(__dirname, "../src");

function collectJsFiles(dir) {
  const results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...collectJsFiles(full));
    } else if (entry.name.endsWith(".js") || entry.name.endsWith(".mjs")) {
      results.push(full);
    }
  }
  return results;
}

test("Design tokens preserve dark-first sanctuary palette and confirm-gated high-intensity modes", () => {
  assert.equal(THEME_TOKENS.colors.canvas, "#121216");
  assert.equal(THEME_TOKENS.colors.surfaceElevated, "#22202B");
  assert.equal(THEME_TOKENS.colors.lavender, "#B7A2E8");
  assert.equal(THEME_TOKENS.colors.sage, "#B5C9A7");
  assert.equal(THEME_TOKENS.colors.roseClay, "#D6A99B");
  assert.equal(THEME_TOKENS.colors.textPrimary, "#F0EBE7");
  assert.equal(THEME_TOKENS.colors.textSecondary, "#AAA5B2");
  assert.ok(THEME_TOKENS.typography.editorial.includes("Cormorant Garamond"));
  assert.ok(THEME_TOKENS.typography.sans.includes("Manrope"));
  assert.equal(COMPANION_MODES.length, 7);

  const rage = COMPANION_MODES.find((m) => m.id === "rage");
  const angry = COMPANION_MODES.find((m) => m.id === "angry");
  assert.equal(rage?.requiresConfirm, true);
  assert.equal(angry?.requiresConfirm, true);

  assert.equal(OFFLINE_HELP_NOW_FALLBACK.requires_llm, false);
  assert.ok(OFFLINE_HELP_NOW_FALLBACK.grounding_steps.length >= 3);
  assert.ok(OFFLINE_HELP_NOW_FALLBACK.resources.length >= 2);

  assert.equal(PASTEL_THEME_TOKENS.id, "pastel");
  assert.equal(PASTEL_THEME_TOKENS.colors.canvas, "#111018");
  assert.equal(PASTEL_THEME_TOKENS.colors.textPrimary, "#F5F1FA");
  assert.equal(PASTEL_THEME_TOKENS.colors.pastelCards.ink, "#1A1424");
});

test("API base URL trims trailing slashes", () => {
  const prev = process.env.NEXT_PUBLIC_API_BASE_URL;
  process.env.NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:8000///";
  try {
    assert.equal(getApiBaseUrl(), "http://127.0.0.1:8000");
  } finally {
    if (prev === undefined) {
      delete process.env.NEXT_PUBLIC_API_BASE_URL;
    } else {
      process.env.NEXT_PUBLIC_API_BASE_URL = prev;
    }
  }
});

test("api-client attaches Authorization Bearer header for protected routes", async () => {
  const calls = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    return new Response(
      JSON.stringify({ id: "u1", username: "quiet_user", checkin_tracking_enabled: false }),
      { status: 200, headers: { "Content-Type": "application/json" } }
    );
  };

  try {
    const me = await fetchCurrentUser("jwt-test-token");
    assert.equal(me.username, "quiet_user");
    assert.equal(calls.length, 1);
    assert.equal(calls[0].init.headers.Authorization, "Bearer jwt-test-token");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("api-client maps HTTP error detail and network offline errors cleanly", async () => {
  const originalFetch = globalThis.fetch;

  globalThis.fetch = async () =>
    new Response(JSON.stringify({ detail: "Invalid credentials" }), {
      status: 401,
      headers: { "Content-Type": "application/json" },
    });

  try {
    await assert.rejects(
      () => loginUser("alice", "wrongpass"),
      (err) => err instanceof ApiError && err.status === 401 && err.message === "Invalid credentials"
    );

    globalThis.fetch = async () => {
      throw new TypeError("fetch failed");
    };

    await assert.rejects(
      () => fetchHelpNow("IN"),
      (err) => err instanceof ApiError && err.isOffline === true && err.status === 0
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("sendChatMessage sends expected payload without embedding API keys", async () => {
  const calls = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    return new Response(
      JSON.stringify({
        reply: "I am here.",
        mode_used: "soft",
        safety: { level: "low", show_crisis_bridge: false },
        provider_used: "ollama",
        inference_location: "on_device",
      }),
      { status: 200, headers: { "Content-Type": "application/json" } }
    );
  };

  try {
    const res = await sendChatMessage("tok-123", {
      message: "Hello",
      mode: "calm",
      provider: "ollama",
    });
    assert.equal(res.reply, "I am here.");
    const sentHeaders = JSON.stringify(calls[0].init.headers);
    assert.equal(calls[0].init.credentials, "include");
    assert.ok(!sentHeaders.includes("GEMINI_API_KEY"));
    assert.ok(!sentHeaders.includes("GROQ_API_KEY"));
    assert.ok(!sentHeaders.includes("NVIDIA_API_KEY"));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("streamChatMessage parses incremental SSE chunks and stops cleanly at [DONE]", async () => {
  const originalFetch = globalThis.fetch;
  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(encoder.encode("data: First calm thought. \n\n"));
      controller.enqueue(encoder.encode("data: Second gentle line.\n\ndata: [DONE]\n\n"));
      controller.close();
    },
  });

  globalThis.fetch = async () =>
    new Response(stream, {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    });

  const chunks = [];
  try {
    const full = await streamChatMessage(
      "tok-sse",
      { message: "hi", mode: "soft" },
      { onChunk: (c) => chunks.push(c) }
    );
    assert.deepEqual(chunks, ["First calm thought. ", "Second gentle line."]);
    assert.equal(full, "First calm thought. Second gentle line.");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("isStreamingEnabledByConfig honors NEXT_PUBLIC_DISABLE_SSE=true for tunnel stability", () => {
  const prev = process.env.NEXT_PUBLIC_DISABLE_SSE;
  try {
    delete process.env.NEXT_PUBLIC_DISABLE_SSE;
    assert.equal(isStreamingEnabledByConfig(), true);
    process.env.NEXT_PUBLIC_DISABLE_SSE = "true";
    assert.equal(isStreamingEnabledByConfig(), false);
  } finally {
    if (prev === undefined) {
      delete process.env.NEXT_PUBLIC_DISABLE_SSE;
    } else {
      process.env.NEXT_PUBLIC_DISABLE_SSE = prev;
    }
  }
});

test("Privacy & security static guard: no localStorage usage or client-side secret leakage", () => {
  const files = collectJsFiles(SRC_DIR);
  assert.ok(files.length >= 12);

  for (const filePath of files) {
    const text = fs.readFileSync(filePath, "utf8");
    const rel = path.relative(SRC_DIR, filePath);

    assert.equal(
      /\blocalStorage\s*\.\s*(?:getItem|setItem|removeItem|clear)\b/.test(text),
      false,
      `Found localStorage API call in ${rel}`
    );
    assert.equal(
      /window\.localStorage/.test(text),
      false,
      `Found window.localStorage reference in ${rel}`
    );
    assert.equal(
      /gsk_[A-Za-z0-9]{10,}|nvapi-[A-Za-z0-9-]{10,}/.test(text),
      false,
      `Found potential hardcoded provider key in ${rel}`
    );
  }
});
