"use client";

import { useEffect, useState } from "react";
import { Check, Copy, Phone, ShieldAlert, Users } from "lucide-react";
import { OFFLINE_HELP_NOW_FALLBACK } from "@/lib/tokens";
import { fetchHelpNow } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";

const TRUSTED_REACH_OUT_TEXT =
  "Hey — I'm having a heavy moment right now and could really use some quiet company or a quick call if you're free.";

export function HelpNowPanel({ region = "IN", compact = false }) {
  const [selectedRegion, setSelectedRegion] = useState(region);
  const [payload, setPayload] = useState(OFFLINE_HELP_NOW_FALLBACK);
  const [loading, setLoading] = useState(false);
  const [offlineFallbackUsed, setOfflineFallbackUsed] = useState(false);
  const [copiedMsg, setCopiedMsg] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchHelpNow(selectedRegion)
      .then((data) => {
        if (!active) return;
        setPayload(data);
        setOfflineFallbackUsed(false);
      })
      .catch(() => {
        if (!active) return;
        setPayload(OFFLINE_HELP_NOW_FALLBACK);
        setOfflineFallbackUsed(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedRegion]);

  const handleCopyTrustedPrompt = async () => {
    try {
      await navigator.clipboard?.writeText(TRUSTED_REACH_OUT_TEXT);
      setCopiedMsg(true);
      setTimeout(() => setCopiedMsg(false), 2400);
    } catch {
      // Clipboard blocked in restricted browser contexts.
    }
  };

  return (
    <div className="space-y-6 text-[var(--foreground)]">
      {/* Header: Strong accessible contrast, zero animated orbit */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--border-hairline)] pb-5">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[var(--help-clay)]">
            Help Now · No AI or Sign-In Required
            {offlineFallbackUsed ? " · Offline Built-In Directory" : ""}
          </p>
          <h2 className="mt-2 font-editorial text-3xl text-[var(--help-heading)] sm:text-4xl">
            {payload.title || "You do not have to carry this alone."}
          </h2>
          <p className="mt-1.5 text-sm text-[var(--help-sub)]">
            Direct support actions, human helplines, and calm grounding steps.
          </p>
        </div>

        <div
          role="group"
          aria-label="Crisis helpline region"
          className="flex items-center gap-2 text-xs"
        >
          {["IN", "US", "UK", "GLOBAL"].map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => setSelectedRegion(code)}
              aria-pressed={selectedRegion === code}
              className={`min-h-[44px] min-w-[44px] rounded-[var(--radius-sm)] border px-3 font-semibold transition-colors ${
                selectedRegion === code
                  ? "border-[var(--help-clay)] bg-[var(--help-urgent-hover)] text-[var(--help-heading)]"
                  : "border-[var(--border-subtle)] bg-[var(--help-pill-bg)] text-[var(--help-sub)] hover:text-[var(--foreground)]"
              }`}
            >
              {code}
            </button>
          ))}
        </div>
      </div>

      {/* Primary Practical Action Hierarchy */}
      <section aria-label="Immediate practical actions" className="grid gap-3 sm:grid-cols-2">
        <a
          href={selectedRegion === "US" ? "tel:911" : selectedRegion === "UK" ? "tel:999" : "tel:112"}
          className="flex min-h-[60px] items-center justify-between rounded-[var(--radius-sm)] border border-[var(--status-urgent-border)] bg-[var(--help-urgent-card)] px-5 py-4 text-left transition-colors hover:bg-[var(--help-urgent-hover)]"
        >
          <div>
            <p className="text-sm font-semibold text-[var(--help-urgent-title)]">
              Immediate Emergency Services
            </p>
            <p className="mt-0.5 text-xs text-[var(--help-urgent-sub)]">
              {selectedRegion === "US"
                ? "Call 911 if in immediate danger"
                : selectedRegion === "UK"
                ? "Call 999 or 111 for urgent care"
                : "Call 112 (India) or local emergency number"}
            </p>
          </div>
          <Phone className="h-5 w-5 shrink-0 text-[var(--help-clay)]" aria-hidden="true" />
        </a>

        <button
          type="button"
          onClick={handleCopyTrustedPrompt}
          className="flex min-h-[60px] items-center justify-between rounded-[var(--radius-sm)] border border-[var(--status-success-border)] bg-[var(--help-sage-card)] px-5 py-4 text-left transition-colors hover:bg-[var(--help-sage-hover)]"
        >
          <div>
            <p className="text-sm font-semibold text-[var(--help-heading)]">
              {copiedMsg ? "Message copied — send to someone trusted" : "Reach a trusted person"}
            </p>
            <p className="mt-0.5 text-xs text-[var(--help-sage-sub)]">
              Copy a low-effort text so you do not have to explain from scratch
            </p>
          </div>
          {copiedMsg ? (
            <Check className="h-5 w-5 shrink-0 text-[var(--sage)]" aria-hidden="true" />
          ) : (
            <Copy className="h-5 w-5 shrink-0 text-[var(--sage)]" aria-hidden="true" />
          )}
        </button>
      </section>

      {/* Verified Regional Human Helplines */}
      <section aria-label="Verified human support lines" className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-[var(--help-heading)]">
            Support Resources ({payload.region || selectedRegion})
          </h3>
          {loading ? (
            <span className="text-xs text-[var(--text-secondary)]">Checking regional directory...</span>
          ) : null}
        </div>
        <div className={compact ? "space-y-2.5" : "grid gap-3 sm:grid-cols-2"}>
          {(payload.resources || OFFLINE_HELP_NOW_FALLBACK.resources).map((resource) => (
            <div
              key={`${resource.name}-${resource.contact}`}
              className="rounded-[var(--radius-sm)] border border-[var(--border-subtle)] bg-[var(--help-card-bg)] p-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-[var(--help-heading)]">{resource.name}</p>
                  <p className="mt-0.5 text-xs text-[var(--help-sub)]">{resource.availability}</p>
                </div>
                <Users className="h-4 w-4 shrink-0 text-[var(--help-clay)]" aria-hidden="true" />
              </div>
              <p className="mt-2.5 font-editorial text-2xl text-[var(--help-clay-strong)]">
                {resource.contact}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Simple Clear Grounding Steps */}
      <section aria-label="Step-by-step grounding" className="space-y-3 border-t border-[var(--border-hairline)] pt-5">
        <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-[var(--sage)]">
          One small breath at a time
        </h3>
        <ol className="space-y-2.5 text-sm leading-relaxed text-[var(--foreground)]">
          {(payload.grounding_steps || OFFLINE_HELP_NOW_FALLBACK.grounding_steps).map(
            (step, index) => (
              <li key={step} className="flex gap-3.5 border-b border-[var(--border-hairline)] pb-2.5 last:border-b-0">
                <span className="font-editorial text-lg text-[var(--sage)]">0{index + 1}</span>
                <span>{step}</span>
              </li>
            )
          )}
        </ol>
      </section>

      <div className="flex items-start gap-2.5 border-t border-[var(--border-hairline)] pt-4 text-xs leading-relaxed text-[var(--help-sub)]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--help-clay)]" aria-hidden="true" />
        <p>{payload.disclaimer || OFFLINE_HELP_NOW_FALLBACK.disclaimer}</p>
      </div>
    </div>
  );
}

export function HelpNowDialog({ open, onOpenChange }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto bg-[var(--help-bg)]">
        <DialogTitle className="sr-only">Help Now Immediate Grounding and Crisis Resources</DialogTitle>
        <DialogDescription className="sr-only">
          High-contrast, LLM-free crisis helplines, emergency links, and calm grounding guidance.
        </DialogDescription>
        <HelpNowPanel compact />
        <div className="mt-6 flex justify-end border-t border-[var(--border-hairline)] pt-4">
          <DialogClose asChild>
            <Button variant="secondary" className="min-h-[46px]">
              Return to quiet space
            </Button>
          </DialogClose>
        </div>
      </DialogContent>
    </Dialog>
  );
}
