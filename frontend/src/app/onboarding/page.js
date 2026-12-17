"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, ArrowRight, CheckCircle2, Cloud, Cpu, Lock, ShieldCheck } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { Button } from "@/components/ui/button";

const STEPS = [
  {
    id: "what-unsaid-is",
    eyebrow: "01 of 03 · Purpose & Limits",
    title: "What UNSAID does — and does not do",
    body: "UNSAID is an emotionally adaptive digital sanctuary for quiet expression and rehearsal.",
    points: [
      "What it does: Companion Chat, Blank Mode for foggy days, Conversation Gym for practicing tough talks, optional Check-ins, and an encrypted Memory Vault.",
      "What it does NOT do: UNSAID is not a licensed therapist, clinician, crisis responder, or diagnostic tool. It never scores or grades your emotions.",
      "Help Now: Verified human crisis lines & grounding stay accessible at any time without signing in or needing an AI model.",
    ],
  },
  {
    id: "privacy-memory",
    eyebrow: "02 of 03 · Sessions, Consent & Encryption",
    title: "Temporary sessions & true encryption boundaries",
    body: "Sensitive data collection never starts silently or preselected.",
    points: [
      "Temporary sessions by default: Active room turns live in browser memory only (never localStorage) and vanish when discarded or closed.",
      "Retention & Memory Vault: Vault notes are encrypted on-device with Web Crypto AES-GCM-256 (7-day TTL, until-delete, or Vault lock). Losing both passphrase and Recovery Key cannot be undone by the server.",
      "Check-in consent: Check-in history saving starts OFF by default and requires your explicit opt-in.",
    ],
  },
  {
    id: "local-vs-cloud",
    eyebrow: "03 of 03 · Local vs Cloud AI Routing",
    title: "How your messages are processed",
    body: "Choose your preferred inference path honestly. Memory Vault storage is encrypted on-device, whereas active Cloud AI chat requires plaintext over TLS.",
    points: [
      "Local Ollama (qwen2.5:3b): Keeps conversation prompts strictly on localhost when running.",
      "Cloud AI (Gemini, Groq, NVIDIA): Routes prompts and any Vault excerpts you explicitly attach over TLS via your backend — never silently transferring between cloud providers.",
      "You can skip this overview, return later from the footer, or adjust providers anytime in Settings.",
    ],
  },
];

export default function OnboardingPage() {
  const router = useRouter();
  const { selectedProvider, setSelectedProvider, setOnboarded } = useAuth();
  const [stepIndex, setStepIndex] = useState(0);

  const step = STEPS[stepIndex];
  const isLast = stepIndex === STEPS.length - 1;

  const handleFinish = () => {
    setOnboarded(true);
    router.push("/");
  };

  return (
    <div className="mx-auto max-w-2xl space-y-8 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-4">
        <p className="editorial-eyebrow text-[var(--lavender)]">{step.eyebrow}</p>
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            {STEPS.map((item, idx) => (
              <span
                key={item.id}
                className={`h-0.5 w-7 transition-colors ${
                  idx <= stepIndex ? "bg-[var(--lavender)]" : "bg-[var(--border-hairline)]"
                }`}
              />
            ))}
          </div>
          <Link href="/" className="text-sm text-[var(--text-secondary)] hover:text-[var(--foreground)]">
            Skip overview
          </Link>
        </div>
      </div>

      <div className="pastel-composer-card space-y-6 rounded-[var(--radius-md)] border border-[var(--border-hairline)] p-6 shadow-[var(--shadow-ambient)] sm:p-8">
        <div>
          <h1 className="font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-5xl">
            {step.title}
          </h1>
          <p className="mt-3 text-base leading-relaxed text-[var(--text-secondary)]">
            {step.body}
          </p>
        </div>

        <ul className="grid gap-3">
          {step.points.map((point) => (
            <li
              key={point}
              className="pastel-option-box flex items-start gap-3 text-sm leading-relaxed text-[var(--foreground)]"
            >
              <CheckCircle2
                className="mt-0.5 h-4 w-4 shrink-0 text-[var(--sage)]"
                aria-hidden="true"
              />
              <span>{point}</span>
            </li>
          ))}
        </ul>

        {isLast ? (
          <div className="space-y-3 pt-2">
            <p className="editorial-eyebrow">Choose default inference preference (optional)</p>
            <div className="grid gap-4 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => setSelectedProvider("ollama")}
                aria-pressed={selectedProvider === "ollama"}
                className={`pastel-card-mint rounded-[var(--radius-sm)] border p-4 text-left transition-colors ${
                  selectedProvider === "ollama"
                    ? "border-[var(--sage)] bg-[var(--surface-elevated)] ring-2 ring-[var(--sage)]/60"
                    : "border-[var(--border-hairline)] bg-[var(--surface)]/70 hover:bg-[var(--surface-elevated)]"
                }`}
              >
                <div className="pastel-card-title flex items-center gap-2 text-base font-medium text-[var(--foreground)]">
                  <Cpu className="h-4 w-4 text-[var(--sage)]" aria-hidden="true" />
                  <span>Local Ollama (on-device)</span>
                </div>
                <p className="pastel-card-sub mt-1 text-sm text-[var(--text-secondary)]">
                  Prompts stay local on your computer when Ollama is running.
                </p>
              </button>

              <button
                type="button"
                onClick={() => setSelectedProvider("gemini")}
                aria-pressed={selectedProvider !== "ollama"}
                className={`pastel-card-lilac rounded-[var(--radius-sm)] border p-4 text-left transition-colors ${
                  selectedProvider !== "ollama"
                    ? "border-[var(--lavender)] bg-[var(--surface-elevated)] ring-2 ring-[var(--lavender)]/60"
                    : "border-[var(--border-hairline)] bg-[var(--surface)]/70 hover:bg-[var(--surface-elevated)]"
                }`}
              >
                <div className="pastel-card-title flex items-center gap-2 text-base font-medium text-[var(--foreground)]">
                  <Cloud className="h-4 w-4 text-[var(--lavender)]" aria-hidden="true" />
                  <span>Cloud Free-Tier (Gemini / Groq)</span>
                </div>
                <p className="pastel-card-sub mt-1 text-sm text-[var(--text-secondary)]">
                  Sent to your chosen cloud provider for replies (Vault storage stays encrypted locally).
                </p>
              </button>
            </div>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-4">
          <div className="flex items-center gap-4">
            {stepIndex > 0 ? (
              <Button
                type="button"
                variant="ghost"
                onClick={() => setStepIndex((prev) => prev - 1)}
                className="gap-1.5"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Back
              </Button>
            ) : (
              <Link href="/" className="text-sm text-[var(--text-secondary)] hover:underline">
                Return to Quiet Room
              </Link>
            )}
            <Link href="/help-now" className="text-sm text-[var(--warm-clay)] hover:underline">
              Help Now resources
            </Link>
          </div>

          {isLast ? (
            <Button type="button" variant="sage" onClick={handleFinish} className="gap-2">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Enter Quiet Room
            </Button>
          ) : (
            <Button
              type="button"
              onClick={() => setStepIndex((prev) => prev + 1)}
              className="gap-1.5"
            >
              Continue
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          )}
        </div>
      </div>

      <p className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
        <Lock className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Zero third-party trackers or behavioral analytics run in UNSAID.</span>
      </p>
    </div>
  );
}
