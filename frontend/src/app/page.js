"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Archive,
  ChevronDown,
  Compass,
  Feather,
  Lock,
  MessageSquareHeart,
  Plus,
  Radio,
  ReceiptText,
  RefreshCw,
  Send,
  ShieldAlert,
  Square,
  Trash2,
  Unlock,
  X,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import {
  discardChatSession,
  fetchMemories,
  isStreamingEnabledByConfig,
  sendChatMessage,
  streamChatMessage,
} from "@/lib/api-client";
import { decryptVaultField } from "@/lib/vault-crypto";
import { UnspokenOrbit } from "@/components/unspoken-orbit";
import { AtmosphereBar } from "@/components/atmosphere-bar";
import { Soundscapes } from "@/components/soundscapes";
import { AuthScreen } from "@/components/auth-screen";
import { ErrorState, LoadingState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";

const LEFT_DOORWAYS = [
  {
    href: "/blank",
    title: "Blank Mode",
    subtitle: "Write freely without pressure",
    icon: Feather,
    pastelClass: "pastel-card-blush",
  },
  {
    href: "/gym",
    title: "Conversation Gym",
    subtitle: "Practice a hard talk privately",
    icon: MessageSquareHeart,
    pastelClass: "pastel-card-lilac",
  },
];

const RIGHT_DOORWAYS = [
  {
    href: "/check-in",
    title: "Emotional Check-in",
    subtitle: "Check in with how you feel",
    icon: Activity,
    pastelClass: "pastel-card-mint",
  },
  {
    href: "/check-in#patterns",
    title: "Pattern Weather",
    subtitle: "See your saved mood trends",
    icon: Compass,
    pastelClass: "pastel-card-sky",
  },
  {
    href: "/vault",
    title: "Memory Vault",
    subtitle: "Your encrypted private notes",
    icon: Archive,
    pastelClass: "pastel-card-butter",
  },
];

export default function QuietRoomPage() {
  const { authLoading, isAuthenticated } = useAuth();

  if (authLoading) {
    return (
      <div className="py-20">
        <LoadingState title="Opening your space..." description="Checking your active session." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <AuthScreen />;
  }

  return <QuietRoomWorkspace />;
}

function QuietRoomWorkspace() {
  const {
    token,
    isAuthenticated,
    reduceMotion,
    atmosphereMode,
    setAtmosphereMode,
    selectedProvider,
    setSelectedProvider,
    onboarded,
    setOnboarded,
    setHelpOpen,
    vaultUnlocked,
    vaultUnlockedState,
  } = useAuth();

  const [draft, setDraft] = useState("");
  const [toneIntensity, setToneIntensity] = useState(3);
  const [rememberSession, setRememberSession] = useState(false); // Temporary session default
  const [useStream, setUseStream] = useState(false);

  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState(null);
  const [authNotice, setAuthNotice] = useState(false);
  const [lastReceipt, setLastReceipt] = useState(null);
  const [showReceiptDetails, setShowReceiptDetails] = useState(false);
  const [discardNotice, setDiscardNotice] = useState("");

  // Vault explicit context picker
  const [showMemoryPicker, setShowMemoryPicker] = useState(false);
  const [decryptedMemories, setDecryptedMemories] = useState([]);
  const [loadingMemories, setLoadingMemories] = useState(false);
  const [selectedMemoryIds, setSelectedMemoryIds] = useState([]);
  const [memoryConsentAck, setMemoryConsentAck] = useState(false);

  const textareaRef = useRef(null);
  const abortControllerRef = useRef(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const prefill = params.get("prefill");
    if (prefill) {
      setDraft(prefill);
    }
  }, []);

  // Automatic tactile textarea height adjustment
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(Math.max(el.scrollHeight, 68), 220)}px`;
  }, [draft]);

  const loadUnlockedVaultMemories = async () => {
    if (!isAuthenticated || !token || !vaultUnlocked || !vaultUnlockedState) return;
    setLoadingMemories(true);
    try {
      const items = await fetchMemories(token);
      const decoded = [];
      for (const item of items || []) {
        try {
          const plain = await decryptVaultField({
            envelopeB64: item.encrypted_data,
            unlockedState: vaultUnlockedState,
            expectedRetention: item.retention,
            expectedScope: "memory",
          });
          decoded.push({ id: item.id, text: plain.plaintext, retention: item.retention });
        } catch {
          // Skip locked or destroyed-key items cleanly.
        }
      }
      setDecryptedMemories(decoded);
    } catch (err) {
      setError(err?.message || "Could not fetch Vault items.");
    } finally {
      setLoadingMemories(false);
    }
  };

  const handleToggleMemoryPicker = () => {
    const next = !showMemoryPicker;
    setShowMemoryPicker(next);
    if (next && vaultUnlocked) {
      loadUnlockedVaultMemories();
    }
  };

  const toggleMemorySelection = (id) => {
    setSelectedMemoryIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 5) return prev;
      return [...prev, id];
    });
  };

  const selectedMemoryTexts = decryptedMemories
    .filter((m) => selectedMemoryIds.includes(m.id))
    .map((m) => m.text);

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setSending(false);
      setMessages((prev) =>
        prev.map((m) =>
          m.streaming ? { ...m, streaming: false, stopped: true } : m
        )
      );
    }
  };

  const handleNewSession = () => {
    handleStopGeneration();
    setMessages([]);
    setError(null);
    setLastFailedPrompt(null);
    setLastReceipt(null);
    setShowReceiptDetails(false);
    setDiscardNotice("");
  };

  const handleDiscardSession = async () => {
    handleNewSession();
    setSelectedMemoryIds([]);
    setMemoryConsentAck(false);
    if (isAuthenticated && token) {
      try {
        await discardChatSession(token);
        setDiscardNotice("Session discarded from memory and logged to your Privacy Receipt.");
      } catch {
        setDiscardNotice("Session cleared from browser memory.");
      }
    } else {
      setDiscardNotice("Session cleared from browser memory.");
    }
  };

  const sendMessageText = async (rawText, { appendUserTurn = true } = {}) => {
    const text = rawText.trim();
    if (!text || sending) return;

    setError(null);
    setLastFailedPrompt(null);
    setAuthNotice(false);
    setDiscardNotice("");

    if (!isAuthenticated || !token) {
      setAuthNotice(true);
      return;
    }

    if (selectedMemoryTexts.length > 0 && !memoryConsentAck) {
      setError(
        "Acknowledge the Vault context disclosure before sending decrypted excerpts for this turn."
      );
      return;
    }

    // Keep active-tab messages in request history for coherent multi-turn conversation
    // while keeping temporary sessions ephemeral (zero DB/localStorage persistence).
    const priorHistory = messages
      .slice(-10)
      .filter((m) => m.content && m.content.trim())
      .map((m) => ({ role: m.role, content: m.content }));

    if (appendUserTurn) {
      setMessages((prev) => [
        ...prev,
        { id: `user-${Date.now()}`, role: "user", content: text },
      ]);
      setDraft("");
    }

    setSending(true);
    const controller = new AbortController();
    abortControllerRef.current = controller;

    const requestPayload = {
      message: text,
      mode: atmosphereMode,
      tone_intensity: toneIntensity,
      conversation_history: priorHistory,
      remember_session: rememberSession,
      provider: selectedProvider || null,
      selected_memories: selectedMemoryTexts,
      memory_consent_acknowledged: selectedMemoryTexts.length > 0 ? memoryConsentAck : false,
    };

    try {
      const streamingAllowed = useStream && isStreamingEnabledByConfig();
      if (streamingAllowed) {
        const streamId = `assistant-${Date.now()}`;
        let receivedChars = 0;
        setMessages((prev) => [
          ...prev,
          {
            id: streamId,
            role: "assistant",
            content: "",
            modeUsed: atmosphereMode,
            inferenceLocation: selectedProvider === "ollama" ? "on_device" : "cloud",
            providerUsed: selectedProvider || "stream",
            streaming: true,
          },
        ]);

        try {
          await streamChatMessage(token, requestPayload, {
            signal: controller.signal,
            onChunk: (chunk) => {
              receivedChars += chunk.length;
              setMessages((prev) =>
                prev.map((m) => (m.id === streamId ? { ...m, content: m.content + chunk } : m))
              );
            },
          });

          setMessages((prev) =>
            prev.map((m) => (m.id === streamId ? { ...m, streaming: false } : m))
          );
        } catch (streamErr) {
          if (streamErr?.name === "AbortError" || receivedChars > 0) {
            throw streamErr;
          }
          // SSE failed before emitting output (e.g. proxy/tunnel buffering); fall back
          // to standard JSON on the exact same provider and safety pipeline.
          const fallbackJson = await sendChatMessage(token, requestPayload);
          const isUrgent =
            fallbackJson?.safety?.level === "urgent" ||
            fallbackJson?.safety?.show_crisis_bridge ||
            Boolean(fallbackJson?.help_now);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === streamId
                ? {
                    ...m,
                    content: fallbackJson.reply,
                    modeUsed: fallbackJson.mode_used,
                    supportStrategy: fallbackJson.support_strategy,
                    inferenceLocation: fallbackJson.inference_location,
                    providerUsed: fallbackJson.provider_used,
                    fallbackUsed: fallbackJson.fallback_used,
                    crisisDetected: isUrgent,
                    streaming: false,
                  }
                : m
            )
          );
          if (fallbackJson.privacy_receipt) {
            setLastReceipt(fallbackJson.privacy_receipt);
          }
        }
      } else {
        const response = await sendChatMessage(token, requestPayload);
        const isUrgent =
          response?.safety?.level === "urgent" ||
          response?.safety?.show_crisis_bridge ||
          Boolean(response?.help_now);

        setMessages((prev) => [
          ...prev,
          {
            id: `assistant-${Date.now()}`,
            role: "assistant",
            content: response.reply,
            modeUsed: response.mode_used,
            supportStrategy: response.support_strategy,
            inferenceLocation: response.inference_location,
            providerUsed: response.provider_used,
            fallbackUsed: response.fallback_used,
            crisisDetected: isUrgent,
          },
        ]);
        if (response.privacy_receipt) {
          setLastReceipt(response.privacy_receipt);
        }
      }
    } catch (err) {
      if (err?.name !== "AbortError") {
        setLastFailedPrompt(text);
        setError(err?.message || "Could not reach the companion backend right now.");
      }
    } finally {
      abortControllerRef.current = null;
      setSending(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    sendMessageText(draft, { appendUserTurn: true });
  };

  const inConversation = messages.length > 0;
  const orbitState = sending
    ? "processing"
    : draft.trim().length > 0
    ? "typing"
    : messages.some((m) => m.role === "assistant")
    ? "ready"
    : "idle";

  const isBrowserLocalHost =
    typeof window !== "undefined" &&
    ["127.0.0.1", "localhost", "::1"].includes(window.location.hostname);

  const inferenceDisclosure =
    selectedProvider === "ollama"
      ? isBrowserLocalHost
        ? "Local Ollama mode selected: prompts stay on localhost when your local daemon responds."
        : "Self-hosted Ollama mode selected: prompts travel over TLS to the host's Ollama instance (not running inside your browser device)."
      : `Cloud provider (${selectedProvider}) selected: active conversation turns are transmitted over TLS to your backend and ${selectedProvider}; cloud inference is not end-to-end encrypted.`;

  return (
    <div className="space-y-12">
      {/* Compact Dismissible Onboarding Strip */}
      {!onboarded && !inConversation ? (
        <div className="flex items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3 text-xs text-[var(--text-secondary)]">
          <p>
            First visit?{" "}
            <Link href="/onboarding" className="text-[var(--lavender)] hover:underline">
              See how local sessions, Vault encryption &amp; AI routing work
            </Link>
            .
          </p>
          <button
            type="button"
            aria-label="Dismiss privacy guide notice"
            onClick={() => setOnboarded(true)}
            className="p-1 text-[var(--text-muted)] hover:text-[var(--foreground)]"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {/* MODE A: Quiet Room Landing Composition */}
      {!inConversation ? (
        <>
          <section aria-labelledby="quiet-room-heading" className="pt-2 sm:pt-4">
            <div className="grid items-end gap-6 lg:grid-cols-[225px_minmax(0,1fr)_225px] lg:gap-8">
              {/* Left Doorways (Desktop — compact anchored cards) */}
              <nav aria-label="Express and rehearse" className="hidden space-y-2 pb-2 lg:block">
                {LEFT_DOORWAYS.map((item) => (
                  <EditorialDoorway key={item.href} item={item} align="left" />
                ))}
              </nav>

              {/* Center Sanctuary Stack */}
              <div className="mx-auto w-full max-w-[660px] text-center">
                <UnspokenOrbit
                  mode={atmosphereMode}
                  state={orbitState}
                  size="hero"
                  reduceMotion={reduceMotion}
                />

                <h1
                  id="quiet-room-heading"
                  className="mt-2 font-editorial text-[42px] font-normal text-[var(--foreground)] sm:text-[54px] lg:text-[60px]"
                >
                  What&apos;s unsaid today?
                </h1>
                <p className="mt-2.5 text-base text-[var(--text-soft)] sm:text-lg">
                  You don&apos;t need to have the right words.
                </p>

                <ComposerSurface
                  textareaRef={textareaRef}
                  draft={draft}
                  setDraft={setDraft}
                  sending={sending}
                  onSubmit={handleSubmit}
                  onStop={handleStopGeneration}
                  rememberSession={rememberSession}
                  setRememberSession={setRememberSession}
                  useStream={useStream}
                  setUseStream={setUseStream}
                  toneIntensity={toneIntensity}
                  setToneIntensity={setToneIntensity}
                  showMemoryPicker={showMemoryPicker}
                  onToggleMemoryPicker={handleToggleMemoryPicker}
                  selectedMemoryCount={selectedMemoryTexts.length}
                  vaultUnlocked={vaultUnlocked}
                  decryptedMemories={decryptedMemories}
                  loadingMemories={loadingMemories}
                  selectedMemoryIds={selectedMemoryIds}
                  onToggleMemorySelection={toggleMemorySelection}
                  memoryConsentAck={memoryConsentAck}
                  setMemoryConsentAck={setMemoryConsentAck}
                  selectedProvider={selectedProvider}
                  setSelectedProvider={setSelectedProvider}
                  inferenceDisclosure={inferenceDisclosure}
                />

                {discardNotice ? (
                  <p role="status" className="mt-3 text-xs text-[var(--sage)]">
                    {discardNotice}
                  </p>
                ) : null}

                {authNotice ? (
                  <AuthRequiredNote />
                ) : null}

                {error ? (
                  <div className="mt-4">
                    <ErrorState
                      message={error}
                      onRetry={
                        lastFailedPrompt
                          ? () => sendMessageText(lastFailedPrompt, { appendUserTurn: false })
                          : () => setError(null)
                      }
                    />
                  </div>
                ) : null}
              </div>

              {/* Right Doorways (Desktop — compact anchored cards) */}
              <nav aria-label="Check-in and memory" className="hidden space-y-2 pb-2 lg:block">
                {RIGHT_DOORWAYS.map((item) => (
                  <EditorialDoorway key={item.href} item={item} align="right" />
                ))}
              </nav>
            </div>

            {/* Mobile/Tablet Single-Column Feature Doorways (hidden on desktop >= 1024px) */}
            <div className="pastel-doorway-list mt-6 flex flex-col gap-2 border-t border-b border-[var(--border-hairline)] lg:hidden">
              {[...LEFT_DOORWAYS, ...RIGHT_DOORWAYS].map((item) => (
                <EditorialDoorway key={item.href} item={item} align="left" />
              ))}
            </div>

            <div className="mt-8">
              <AtmosphereBar activeMode={atmosphereMode} onSelectMode={setAtmosphereMode} />
            </div>
          </section>

          <div className="mx-auto max-w-4xl border-t border-[var(--border-hairline)] pt-10">
            <Soundscapes reduceMotion={reduceMotion} />
          </div>
        </>
      ) : (
        /* MODE B: Intimate Editorial Conversation Space */
        <section
          aria-label="Companion conversation"
          className="mx-auto max-w-2xl space-y-8 py-2 sm:py-4"
        >
          {/* Quiet Conversation Header with mini Unspoken Orbit */}
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
            <div className="flex items-center gap-3.5">
              <UnspokenOrbit
                mode={atmosphereMode}
                state={orbitState}
                size="mini"
                reduceMotion={reduceMotion}
                className="mx-0"
              />
              <div>
                <p className="editorial-eyebrow text-[var(--lavender)]">
                  Quiet Conversation · {atmosphereMode}
                </p>
                <p className="text-xs text-[var(--text-secondary)]">
                  {rememberSession ? "In-memory multi-turn session" : "Temporary session (default)"}
                  {selectedProvider === "ollama" ? " · Local Ollama" : ` · Cloud (${selectedProvider})`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs">
              <button
                type="button"
                onClick={handleNewSession}
                className="inline-flex items-center gap-1 text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                New session
              </button>
              <button
                type="button"
                onClick={handleDiscardSession}
                className="inline-flex items-center gap-1 text-[var(--warm-clay)] hover:underline"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Discard
              </button>
            </div>
          </div>

          {/* Spacious Editorial Dialogue Stream */}
          <div className="space-y-8">
            {messages.map((turn) => (
              <article
                key={turn.id}
                className={
                  turn.role === "user"
                    ? "border-l border-[var(--border-strong)] pl-5"
                    : turn.crisisDetected
                    ? "rounded-[var(--radius-md)] border border-[var(--status-urgent-border)] bg-[var(--status-urgent-bg)] p-6"
                    : "pl-0"
                }
              >
                <header className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <span
                    className={`editorial-eyebrow ${
                      turn.role === "user" ? "text-[var(--text-muted)]" : "text-[var(--lavender)]"
                    }`}
                  >
                    {turn.role === "user" ? "You" : "UNSAID"}
                  </span>

                  {turn.role === "assistant" && turn.inferenceLocation ? (
                    <span className="text-[11px] text-[var(--text-muted)]">
                      {turn.inferenceLocation === "cloud"
                        ? `Cloud · ${turn.providerUsed}`
                        : turn.inferenceLocation === "on_device"
                        ? isBrowserLocalHost
                          ? "Local · Ollama"
                          : "Self-hosted · Ollama"
                        : "Safe local fallback"}
                      {turn.modeUsed ? ` · ${turn.modeUsed}` : ""}
                    </span>
                  ) : null}
                </header>

                {turn.fallbackUsed ? (
                  <p className="mb-2 text-xs text-[var(--warm-clay)]">
                    Selected AI provider unavailable — safe deterministic fallback answered without transferring to another cloud service.
                  </p>
                ) : null}

                <p
                  className={`max-w-prose whitespace-pre-wrap leading-relaxed ${
                    turn.role === "user"
                      ? "text-sm text-[var(--text-secondary)]"
                      : "text-base text-[var(--foreground)]"
                  }`}
                >
                  {turn.content || (turn.streaming ? "..." : "")}
                </p>

                {turn.stopped ? (
                  <p className="mt-2 text-xs text-[var(--text-muted)]">Generation stopped.</p>
                ) : null}

                {turn.crisisDetected ? (
                  <div className="mt-4 flex items-center gap-2 border-t border-[var(--border-hairline)] pt-3">
                    <ShieldAlert className="h-4 w-4 text-[var(--warm-clay)]" aria-hidden="true" />
                    <button
                      type="button"
                      onClick={() => setHelpOpen(true)}
                      className="text-xs font-medium text-[var(--warm-clay)] hover:underline"
                    >
                      Open Help Now verified human support →
                    </button>
                  </div>
                ) : null}
              </article>
            ))}

            {sending && !useStream ? (
              <LoadingState
                title="Listening quietly..."
                description="Safety rules and strategy checks run before phrasing."
              />
            ) : null}
          </div>

          {error ? (
            <div className="space-y-2">
              <ErrorState
                message={error}
                onRetry={
                  lastFailedPrompt
                    ? () => sendMessageText(lastFailedPrompt, { appendUserTurn: false })
                    : () => setError(null)
                }
              />
              {lastFailedPrompt ? (
                <button
                  type="button"
                  onClick={() => sendMessageText(lastFailedPrompt, { appendUserTurn: false })}
                  className="inline-flex items-center gap-1.5 text-xs text-[var(--lavender)] hover:underline"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry last message
                </button>
              ) : null}
            </div>
          ) : null}

          {lastReceipt ? (
            <div className="border-t border-[var(--border-hairline)] pt-3 text-xs text-[var(--text-secondary)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setShowReceiptDetails((p) => !p)}
                  className="inline-flex items-center gap-1.5 text-[var(--foreground)] hover:text-[var(--lavender)]"
                >
                  <ReceiptText className="h-3.5 w-3.5 text-[var(--sage)]" aria-hidden="true" />
                  <span>Privacy receipt for this turn</span>
                  <ChevronDown className="h-3 w-3" aria-hidden="true" />
                </button>
                <Link href="/vault" className="text-[var(--lavender)] hover:underline">
                  Full Vault &amp; log →
                </Link>
              </div>
              {showReceiptDetails ? (
                <p className="mt-2 text-[11px] leading-relaxed text-[var(--text-muted)]">
                  Inference: {lastReceipt.inference_location} ({lastReceipt.provider_name || "local"}) · Shared Vault excerpts: {lastReceipt.shared_memory_count || 0} · Shared externally: {lastReceipt.shared_externally ? "Yes (consented cloud turn)" : "No"} · Key holder: {lastReceipt.encryption_key_holder}.
                </p>
              ) : null}
            </div>
          ) : null}

          <div className="space-y-5 border-t border-[var(--border-hairline)] pt-6">
            <ComposerSurface
              textareaRef={textareaRef}
              draft={draft}
              setDraft={setDraft}
              sending={sending}
              onSubmit={handleSubmit}
              onStop={handleStopGeneration}
              rememberSession={rememberSession}
              setRememberSession={setRememberSession}
              useStream={useStream}
              setUseStream={setUseStream}
              toneIntensity={toneIntensity}
              setToneIntensity={setToneIntensity}
              showMemoryPicker={showMemoryPicker}
              onToggleMemoryPicker={handleToggleMemoryPicker}
              selectedMemoryCount={selectedMemoryTexts.length}
              vaultUnlocked={vaultUnlocked}
              decryptedMemories={decryptedMemories}
              loadingMemories={loadingMemories}
              selectedMemoryIds={selectedMemoryIds}
              onToggleMemorySelection={toggleMemorySelection}
              memoryConsentAck={memoryConsentAck}
              setMemoryConsentAck={setMemoryConsentAck}
              selectedProvider={selectedProvider}
              setSelectedProvider={setSelectedProvider}
              inferenceDisclosure={inferenceDisclosure}
            />
            <AtmosphereBar activeMode={atmosphereMode} onSelectMode={setAtmosphereMode} />
          </div>
        </section>
      )}
    </div>
  );
}

function ComposerSurface({
  textareaRef,
  draft,
  setDraft,
  sending,
  onSubmit,
  onStop,
  rememberSession,
  setRememberSession,
  useStream,
  setUseStream,
  toneIntensity,
  setToneIntensity,
  showMemoryPicker,
  onToggleMemoryPicker,
  selectedMemoryCount,
  vaultUnlocked,
  decryptedMemories,
  loadingMemories,
  selectedMemoryIds,
  onToggleMemorySelection,
  memoryConsentAck,
  setMemoryConsentAck,
  selectedProvider,
  setSelectedProvider,
  inferenceDisclosure,
}) {
  return (
    <div className="mt-6 space-y-3 text-left">
      <form onSubmit={onSubmit}>
        <div className="pastel-composer-card rounded-[var(--radius-md)] border border-[var(--border-hairline)] p-4 shadow-[var(--shadow-ambient)] transition-colors focus-within:border-[var(--lavender)]/50 sm:p-5">
          <label htmlFor="quiet-room-input" className="sr-only">
            Share what is on your mind
          </label>
          <Textarea
            ref={textareaRef}
            id="quiet-room-input"
            rows={2}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent?.isComposing) {
                e.preventDefault();
                onSubmit(e);
              }
            }}
            caretClassName="left-0 top-[5px]"
            idlePaddingClass="pl-2.5"
            placeholder="Start anywhere. It doesn't have to make sense yet."
            className="w-full resize-none bg-transparent text-base leading-relaxed text-[var(--foreground)] placeholder:text-[var(--text-placeholder)] focus:outline-none sm:text-[17px]"
          />

          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] pt-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-[var(--text-soft)]">
              <button
                type="button"
                onClick={() => setRememberSession((prev) => !prev)}
                aria-pressed={!rememberSession}
                className="inline-flex items-center gap-1.5 hover:text-[var(--foreground)]"
              >
                <Lock className="h-3 w-3 text-[var(--sage)]" aria-hidden="true" />
                <span>{!rememberSession ? "Temporary session" : "Multi-turn context"}</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  if (isStreamingEnabledByConfig()) {
                    setUseStream((prev) => !prev);
                  }
                }}
                disabled={!isStreamingEnabledByConfig()}
                aria-pressed={useStream && isStreamingEnabledByConfig()}
                title={
                  isStreamingEnabledByConfig()
                    ? "Toggle between Standard JSON and SSE streaming"
                    : "Standard JSON mode locked for tunnel proxy stability"
                }
                className={`inline-flex items-center gap-1.5 hover:text-[var(--foreground)] disabled:cursor-not-allowed disabled:opacity-70 ${
                  useStream && isStreamingEnabledByConfig() ? "text-[var(--lavender)]" : ""
                }`}
              >
                <Radio className="h-3 w-3" aria-hidden="true" />
                <span>
                  {!isStreamingEnabledByConfig()
                    ? "Standard (Tunnel-safe)"
                    : useStream
                    ? "Streaming"
                    : "Standard"}
                </span>
              </button>

              <button
                type="button"
                onClick={onToggleMemoryPicker}
                aria-expanded={showMemoryPicker}
                className={`inline-flex items-center gap-1.5 hover:text-[var(--foreground)] ${
                  selectedMemoryCount > 0 ? "text-[var(--warm-clay)]" : ""
                }`}
              >
                {vaultUnlocked ? (
                  <Unlock className="h-3 w-3 text-[var(--sage)]" aria-hidden="true" />
                ) : (
                  <Archive className="h-3 w-3" aria-hidden="true" />
                )}
                <span>Vault context ({selectedMemoryCount})</span>
              </button>

              <label htmlFor="tone-intensity-select" className="sr-only">
                Tone directness
              </label>
              <select
                id="tone-intensity-select"
                value={toneIntensity}
                onChange={(e) => setToneIntensity(Number(e.target.value))}
                className="bg-transparent text-sm text-[var(--text-soft)] focus:outline-none cursor-pointer"
              >
                <option value={1} className="bg-[var(--surface)] text-[var(--foreground)]">Tone 1 · Softest</option>
                <option value={2} className="bg-[var(--surface)] text-[var(--foreground)]">Tone 2 · Gentle</option>
                <option value={3} className="bg-[var(--surface)] text-[var(--foreground)]">Tone 3 · Balanced</option>
                <option value={4} className="bg-[var(--surface)] text-[var(--foreground)]">Tone 4 · Clear</option>
                <option value={5} className="bg-[var(--surface)] text-[var(--foreground)]">Tone 5 · Direct</option>
              </select>

              <label htmlFor="composer-provider-select" className="sr-only">
                AI Model Provider
              </label>
              <select
                id="composer-provider-select"
                value={selectedProvider}
                onChange={(e) => setSelectedProvider(e.target.value)}
                className="rounded-full border border-[var(--border-subtle)] bg-[var(--surface-elevated)]/70 px-2.5 py-0.5 text-sm text-[var(--foreground)] focus:outline-none cursor-pointer"
              >
                <option value="ollama" className="bg-[var(--surface)] text-[var(--foreground)]">Model: Ollama (Local)</option>
                <option value="gemini" className="bg-[var(--surface)] text-[var(--foreground)]">Model: Gemini (Cloud)</option>
                <option value="groq" className="bg-[var(--surface)] text-[var(--foreground)]">Model: Groq (Cloud)</option>
                <option value="nvidia" className="bg-[var(--surface)] text-[var(--foreground)]">Model: NVIDIA (Cloud)</option>
              </select>
            </div>

            {sending ? (
              <button
                type="button"
                onClick={onStop}
                className="inline-flex min-h-[36px] items-center gap-1.5 text-xs font-medium text-[var(--warm-clay)] hover:underline"
              >
                <Square className="h-3 w-3" aria-hidden="true" />
                Stop
              </button>
            ) : (
              <button
                type="submit"
                disabled={!draft.trim()}
                aria-label="Send message"
                className="inline-flex min-h-[38px] items-center gap-1.5 text-sm font-medium text-[var(--foreground)] transition-colors hover:text-[var(--lavender)] disabled:opacity-45"
              >
                <span>Enter to begin</span>
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </form>

      {/* Expandable Vault Memory Context Selector */}
      {showMemoryPicker ? (
        <div className="rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface)]/85 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium text-[var(--foreground)]">
              Include decrypted Vault excerpts (explicit opt-in)
            </p>
            <Link href="/vault" className="text-[var(--lavender)] hover:underline">
              Open Vault →
            </Link>
          </div>

          {!vaultUnlocked ? (
            <p className="mt-2 text-[var(--text-secondary)]">
              Your Memory Vault is locked.{" "}
              <Link href="/vault" className="text-[var(--lavender)] underline">
                Unlock your passphrase on-device
              </Link>{" "}
              to attach notes safely.
            </p>
          ) : loadingMemories ? (
            <p className="mt-2 text-[var(--text-muted)]">Decrypting locally...</p>
          ) : decryptedMemories.length === 0 ? (
            <p className="mt-2 text-[var(--text-secondary)]">
              No decrypted Vault records available yet.
            </p>
          ) : (
            <div className="mt-2 divide-y divide-[var(--border-hairline)]">
              {decryptedMemories.map((item) => (
                <label key={item.id} className="flex cursor-pointer items-start gap-2.5 py-2">
                  <input
                    type="checkbox"
                    checked={selectedMemoryIds.includes(item.id)}
                    onChange={() => onToggleMemorySelection(item.id)}
                    className="mt-0.5"
                  />
                  <span className="flex-1 text-[var(--foreground)]">{item.text}</span>
                </label>
              ))}
            </div>
          )}

          {selectedMemoryCount > 0 ? (
            <label className="mt-3 flex cursor-pointer items-start gap-2 border-l-2 border-[var(--warm-clay)] bg-[var(--status-urgent-bg)] p-3 text-[var(--foreground)]">
              <input
                type="checkbox"
                checked={memoryConsentAck}
                onChange={(e) => setMemoryConsentAck(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I consent to decrypting and sharing these {selectedMemoryCount} note(s) with{" "}
                <strong>
                  {selectedProvider === "ollama"
                    ? "Local Ollama (localhost only)"
                    : `Cloud provider (${selectedProvider})`}
                </strong>{" "}
                for this single turn.
              </span>
            </label>
          ) : null}
        </div>
      ) : null}

      {/* Progressive Privacy Disclosure */}
      <details className="text-center text-sm text-[var(--text-secondary)]">
        <summary className="cursor-pointer hover:text-[var(--foreground)]">
          Privacy &amp; AI routing details (Press Enter to send)
        </summary>
        <p className="mx-auto mt-2 max-w-xl leading-relaxed text-[var(--text-soft)]">
          {inferenceDisclosure} Current chat turns stay in memory only and clear on exit.
        </p>
      </details>
    </div>
  );
}

function AuthRequiredNote() {
  return (
    <div className="mt-5 border-t border-b border-[var(--border-hairline)] py-5 text-left text-sm">
      <p className="font-editorial text-2xl text-[var(--foreground)]">
        Sign in to converse with UNSAID
      </p>
      <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
        Companion replies route through your authenticated account so safety checks and Privacy Receipts remain private. Help Now and Blank Mode work immediately without an account.
      </p>
      <div className="mt-4 flex flex-wrap gap-3">
        <Button asChild size="sm">
          <Link href="/auth">Sign in or create account</Link>
        </Button>
        <Button asChild variant="outline" size="sm">
          <Link href="/blank">Try Blank Mode</Link>
        </Button>
      </div>
    </div>
  );
}

function EditorialDoorway({ item, align = "left" }) {
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      className={`pastel-doorway-card ${item.pastelClass || ""} group flex items-center gap-2.5 border-b border-[var(--border-hairline)] py-2.5 last:border-b-0 ${
        align === "right" ? "justify-between text-right" : "justify-start text-left"
      }`}
    >
      {align === "left" ? (
        <Icon
          className="h-4 w-4 shrink-0 text-[var(--text-dim)] transition-colors group-hover:text-[var(--lavender)]"
          aria-hidden="true"
        />
      ) : null}
      <div className="min-w-0">
        <p className="pastel-card-title text-[15px] font-semibold leading-tight text-[var(--foreground)] transition-colors group-hover:text-[var(--lavender)]">
          {item.title}
        </p>
        <p className="pastel-card-sub mt-0.5 text-[13px] leading-snug text-[var(--text-soft)]">
          {item.subtitle}
        </p>
      </div>
      {align === "right" ? (
        <Icon
          className="h-4 w-4 shrink-0 text-[var(--text-dim)] transition-colors group-hover:text-[var(--sage)]"
          aria-hidden="true"
        />
      ) : null}
    </Link>
  );
}
