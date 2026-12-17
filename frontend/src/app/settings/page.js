"use client";

import { useState } from "react";
import Link from "next/link";
import { LogOut } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { COMPANION_MODES } from "@/lib/tokens";
import { ErrorState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";

const PROVIDERS = [
  {
    id: "ollama",
    label: "Ollama (Local · qwen2.5:3b)",
    note: "Localhost only when running; zero cloud spend",
    pastelClass: "pastel-card-mint",
  },
  {
    id: "gemini",
    label: "Gemini Free Tier",
    note: "Cloud API routed through your backend",
    pastelClass: "pastel-card-lilac",
  },
  {
    id: "groq",
    label: "Groq Free Tier",
    note: "Cloud API routed through your backend",
    pastelClass: "pastel-card-blush",
  },
  {
    id: "nvidia",
    label: "NVIDIA NIM Free Tier",
    note: "Cloud API routed through your backend",
    pastelClass: "pastel-card-sky",
  },
];

export default function SettingsPage() {
  const {
    user,
    isAuthenticated,
    reduceMotion,
    setReduceMotion,
    textReadability,
    setTextReadability,
    colorTheme,
    setColorTheme,
    selectedProvider,
    setSelectedProvider,
    atmosphereMode,
    setAtmosphereMode,
    savePreferences,
    logout,
  } = useAuth();

  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");

  const handleToggleTracking = async (checked) => {
    setError("");
    setStatusMessage("");
    setSaving(true);
    try {
      await savePreferences({ checkin_tracking_enabled: checked });
      setStatusMessage(
        checked
          ? "Check-in trend consent enabled on your account."
          : "Check-in trend consent paused on your account."
      );
    } catch (err) {
      setError(err?.message || "Could not update preferences.");
    } finally {
      setSaving(false);
    }
  };

  const handleDefaultModeChange = async (modeId) => {
    setAtmosphereMode(modeId);
    if (!isAuthenticated) {
      setStatusMessage("Default atmosphere updated for this browser tab session.");
      return;
    }
    setError("");
    setStatusMessage("");
    setSaving(true);
    try {
      await savePreferences({ preferred_mode: modeId });
      setStatusMessage(`Default atmosphere saved as "${modeId}".`);
    } catch (err) {
      setError(err?.message || "Could not persist default mode.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-10 py-6">
      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="editorial-eyebrow text-[var(--lavender)]">Sanctuary Settings</p>
        <h1 className="mt-2 font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-5xl">
          Control &amp; Boundaries
        </h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Manage appearance, conversation atmosphere, AI routing, privacy consent, accessibility, and account state.
        </p>
      </header>

      {error ? <ErrorState message={error} onRetry={() => setError("")} /> : null}
      {statusMessage ? (
        <div
          role="status"
          aria-live="polite"
          className="border-l-2 border-[var(--sage)] bg-[var(--status-success-bg)] px-4 py-3 text-sm text-[var(--foreground)]"
        >
          {statusMessage}
        </div>
      ) : null}

      <div className="divide-y divide-[var(--border-hairline)]">
        {/* 1. Appearance */}
        <section aria-labelledby="settings-appearance" className="space-y-4 py-6">
          <div>
            <p className="editorial-eyebrow">1. Appearance</p>
            <h2 id="settings-appearance" className="mt-1 font-editorial text-2xl text-[var(--foreground)]">
              Sanctuary Mood Theme &amp; Reading Size
            </h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">
              Pick Obsidian Dark or Pastel (keeps night comfort with standout pastel cards).
            </p>
          </div>

          <div className="flex flex-wrap gap-3" role="group" aria-label="Sanctuary color theme">
            <button
              type="button"
              onClick={() => setColorTheme("obsidian")}
              aria-pressed={colorTheme === "obsidian"}
              className={`inline-flex items-center gap-2.5 rounded-[var(--radius-sm)] border px-4 py-2.5 text-sm transition-colors cursor-pointer ${
                colorTheme === "obsidian"
                  ? "border-[var(--lavender)] bg-[var(--surface-elevated)] font-medium text-[var(--foreground)]"
                  : "border-[var(--border-hairline)] bg-[var(--surface)]/70 text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              }`}
            >
              <span className="h-3.5 w-3.5 rounded-full bg-[#191820] ring-1 ring-[#B7A2E8]/60" aria-hidden="true" />
              Obsidian Dark
            </button>
            <button
              type="button"
              onClick={() => setColorTheme("pastel")}
              aria-pressed={colorTheme === "pastel"}
              className={`inline-flex items-center gap-2.5 rounded-[var(--radius-sm)] border px-4 py-2.5 text-sm transition-colors cursor-pointer ${
                colorTheme === "pastel"
                  ? "border-transparent bg-[#D5BAFC] font-medium text-[#1A1424]"
                  : "border-[var(--border-hairline)] bg-[var(--surface)]/70 text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              }`}
            >
              <span className="h-3.5 w-3.5 rounded-full bg-[#F8C1CF]" aria-hidden="true" />
              Pastel Sanctuary
            </button>
          </div>

          <div className="flex flex-wrap gap-3 text-sm" role="group" aria-label="Text readability size">
            <button
              type="button"
              onClick={() => setTextReadability("comfortable")}
              aria-pressed={textReadability === "comfortable"}
              className="pastel-option-pill cursor-pointer text-sm"
            >
              Comfortable text (17px)
            </button>
            <button
              type="button"
              onClick={() => setTextReadability("relaxed")}
              aria-pressed={textReadability === "relaxed"}
              className="pastel-option-pill cursor-pointer text-sm"
            >
              Relaxed reading scale (19px)
            </button>
          </div>
        </section>

        {/* 2. Conversation preferences */}
        <section aria-labelledby="settings-conversation" className="space-y-4 py-6">
          <div>
            <p className="editorial-eyebrow">2. Conversation Preferences</p>
            <h2 id="settings-conversation" className="mt-1 font-editorial text-2xl text-[var(--foreground)]">
              Default room atmosphere
            </h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">
              Urgent safety checks always come first, regardless of selected mood.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            {COMPANION_MODES.map((mode) => (
              <button
                key={mode.id}
                type="button"
                disabled={saving}
                onClick={() => handleDefaultModeChange(mode.id)}
                aria-pressed={atmosphereMode === mode.id}
                className="pastel-option-pill text-sm cursor-pointer"
              >
                {mode.label}
              </button>
            ))}
          </div>
        </section>

        {/* 3. AI provider */}
        <section aria-labelledby="settings-provider" className="space-y-4 py-6">
          <div>
            <p className="editorial-eyebrow">3. AI Provider</p>
            <h2 id="settings-provider" className="mt-1 font-editorial text-2xl text-[var(--foreground)]">
              Selected inference path
            </h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">
              Prompts go only to the provider you choose — never switched silently behind your back.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {PROVIDERS.map((provider) => (
              <button
                key={provider.id}
                type="button"
                onClick={() => setSelectedProvider(provider.id)}
                aria-pressed={selectedProvider === provider.id}
                className={`${provider.pastelClass} rounded-[var(--radius-sm)] border p-4 text-left transition-colors ${
                  selectedProvider === provider.id
                    ? "border-[var(--lavender)] bg-[var(--surface-elevated)] ring-2 ring-[var(--lavender)]/60"
                    : "border-[var(--border-hairline)] bg-[var(--surface)]/70 hover:bg-[var(--surface-elevated)]"
                }`}
              >
                <p className="pastel-card-title text-base font-medium text-[var(--foreground)]">
                  {provider.label}
                </p>
                <p className="pastel-card-sub mt-0.5 text-sm text-[var(--text-secondary)]">
                  {provider.note}
                </p>
              </button>
            ))}
          </div>
        </section>

        {/* 4. Privacy and memory */}
        <section aria-labelledby="settings-privacy" className="space-y-4 py-6">
          <div>
            <p className="editorial-eyebrow">4. Privacy &amp; Memory</p>
            <h2 id="settings-privacy" className="mt-1 font-editorial text-2xl text-[var(--foreground)]">
              Check-in consent &amp; encrypted archive
            </h2>
          </div>

          {isAuthenticated && user ? (
            <div className="flex items-center justify-between gap-6">
              <div>
                <p className="text-base font-medium text-[var(--foreground)]">
                  Allow Pattern Weather tracking
                </p>
                <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
                  Saves check-in history only when server settings, this switch, and your per-submit consent are all ON.
                </p>
              </div>
              <Switch
                disabled={saving}
                checked={Boolean(user.checkin_tracking_enabled)}
                onCheckedChange={handleToggleTracking}
                aria-label="Allow Pattern Weather tracking"
              />
            </div>
          ) : (
            <p className="text-sm text-[var(--text-secondary)]">
              Sign in to adjust check-in history consent.
            </p>
          )}

          <div className="flex flex-wrap gap-6 text-sm">
            <Link href="/vault" className="text-[var(--lavender)] hover:underline">
              Open Memory Vault &amp; Privacy Receipts →
            </Link>
            <Link href="/onboarding" className="text-[var(--text-secondary)] hover:underline">
              Review privacy overview
            </Link>
          </div>

          <details className="text-sm text-[var(--text-secondary)]">
            <summary className="cursor-pointer hover:text-[var(--foreground)]">
              Technical encryption details
            </summary>
            <p className="mt-2 leading-relaxed">
              Memory Vault seals notes on your device using Web Crypto PBKDF2-SHA256 (`210,000` iterations) + AES-GCM-256 with unique 12-byte IVs and bound AAD. Active chats stay in memory only without `localStorage`.
            </p>
          </details>
        </section>

        {/* 5. Accessibility */}
        <section aria-labelledby="settings-accessibility" className="flex items-center justify-between gap-6 py-6">
          <div>
            <p className="editorial-eyebrow">5. Accessibility</p>
            <h2 id="settings-accessibility" className="mt-1 font-editorial text-2xl text-[var(--foreground)]">
              Reduce motion
            </h2>
            <p className="mt-1 text-sm leading-relaxed text-[var(--text-secondary)]">
              Turns off the gentle drift animation across every screen (also respects your system setting).
            </p>
          </div>
          <Switch
            checked={reduceMotion}
            onCheckedChange={setReduceMotion}
            aria-label="Reduce motion across sanctuary"
          />
        </section>

        {/* 6. Account */}
        <section aria-labelledby="settings-account" className="space-y-4 py-6">
          <p className="editorial-eyebrow">6. Account</p>
          <h2 id="settings-account" className="font-editorial text-2xl text-[var(--foreground)]">
            Session ownership
          </h2>
          {isAuthenticated && user ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-[var(--text-muted)]">
                Signed in as <strong className="text-[var(--foreground)]">{user.username}</strong>
              </span>
              <Button variant="outline" size="sm" onClick={logout} className="gap-2">
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                Sign out
              </Button>
            </div>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-[var(--text-secondary)]">
                Sign in to manage preferences, Vault ciphertext, and Privacy Receipts.
              </p>
              <Button asChild size="sm">
                <Link href="/auth">Sign in</Link>
              </Button>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
