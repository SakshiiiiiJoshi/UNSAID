"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { COMPANION_MODES } from "@/lib/tokens";
import { Button } from "@/components/ui/button";

export function AtmosphereBar({ activeMode = "auto", onSelectMode }) {
  const [hoveredMode, setHoveredMode] = useState(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [pendingConfirmMode, setPendingConfirmMode] = useState(null);

  const selectedObj =
    COMPANION_MODES.find((m) => m.id === activeMode) || COMPANION_MODES[0];
  const inspectedObj = hoveredObjOrSelected(hoveredMode, selectedObj);

  const handleSelect = (mode) => {
    if (mode.requiresConfirm && activeMode !== mode.id) {
      setPendingConfirmMode(mode);
      return;
    }
    setPendingConfirmMode(null);
    onSelectMode(mode.id);
    setMobileOpen(false);
  };

  return (
    <div className="w-full max-w-2xl mx-auto space-y-3">
      {/* Desktop: compact pill-bordered rail matching Quiet Room reference */}
      <div className="hidden sm:block space-y-2 text-center">
        <div
          role="group"
          aria-label="Conversation atmosphere mode"
          className="inline-flex flex-wrap items-center justify-center gap-1 rounded-full border border-[var(--border-hairline)] bg-[var(--surface)]/78 px-3 py-1.5 shadow-[var(--shadow-ambient)]"
        >
          <span className="px-1.5 text-sm text-[var(--text-secondary)]">
            Atmosphere:
          </span>
          {COMPANION_MODES.map((mode) => {
            const isSelected = activeMode === mode.id;
            return (
              <button
                key={mode.id}
                type="button"
                onClick={() => handleSelect(mode)}
                onMouseEnter={() => setHoveredMode(mode)}
                onMouseLeave={() => setHoveredMode(null)}
                onFocus={() => setHoveredMode(mode)}
                onBlur={() => setHoveredMode(null)}
                aria-pressed={isSelected}
                className="pastel-option-pill inline-flex min-h-[32px] items-center gap-1.5 !px-2.5 !py-1 text-sm whitespace-nowrap cursor-pointer"
              >
                <span
                  aria-hidden="true"
                  className="h-2 w-2 rounded-full ring-1 ring-[#1A1424]/25"
                  style={{ backgroundColor: mode.dotColor }}
                />
                <span>{mode.label}</span>
              </button>
            );
          })}
        </div>

        {/* Live explanation of hovered or active mode behavior */}
        <p className="text-sm text-[var(--text-soft)]" aria-live="polite">
          <span className="font-semibold text-[var(--foreground)]">{inspectedObj.label}:</span>{" "}
          {inspectedObj.subtitle}
          {inspectedObj.requiresConfirm && inspectedObj.id !== activeMode
            ? " (Asks confirmation first; safety rules stay active.)"
            : ""}
        </p>
      </div>

      {/* Mobile: accessible expandable selector without horizontal overflow */}
      <div className="sm:hidden space-y-2">
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-controls="mobile-atmosphere-list"
          className="flex min-h-[46px] w-full items-center justify-between rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface)]/80 px-4 py-2.5 text-left"
        >
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: selectedObj.dotColor }}
            />
            <div>
              <p className="text-sm font-medium text-[var(--foreground)]">
                Atmosphere · {selectedObj.label}
              </p>
              <p className="text-xs text-[var(--text-soft)]">
                {selectedObj.subtitle}
              </p>
            </div>
          </div>
          {mobileOpen ? (
            <ChevronUp className="h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
          )}
        </button>

        {mobileOpen ? (
          <div
            id="mobile-atmosphere-list"
            role="group"
            aria-label="Choose conversation atmosphere"
            className="divide-y divide-[var(--border-hairline)] rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface)] px-4"
          >
            {COMPANION_MODES.map((mode) => {
              const isSelected = activeMode === mode.id;
              return (
                <button
                  key={mode.id}
                  type="button"
                  onClick={() => handleSelect(mode)}
                  aria-pressed={isSelected}
                  className="flex w-full items-start gap-3 py-3 text-left"
                >
                  <span
                    aria-hidden="true"
                    className="mt-1.5 h-2 w-2 shrink-0 rounded-full"
                    style={{ backgroundColor: mode.dotColor }}
                  />
                  <div className="flex-1">
                    <p
                      className={`text-sm font-medium ${
                        isSelected ? "text-[var(--lavender)]" : "text-[var(--foreground)]"
                      }`}
                    >
                      {mode.label}
                      {isSelected ? " (Selected)" : ""}
                    </p>
                    <p className="mt-0.5 text-xs text-[var(--text-soft)]">
                      {mode.subtitle}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        ) : null}
      </div>

      {pendingConfirmMode ? (
        <div
          role="region"
          aria-label="Mode intensity confirmation"
          className="flex flex-wrap items-center justify-between gap-3 border-l-2 border-[var(--warm-clay)] bg-[var(--status-urgent-bg)] px-4 py-3 text-left text-xs text-[var(--text-secondary)]"
        >
          <p>
            <strong className="text-[var(--foreground)]">{pendingConfirmMode.label}</strong>{" "}
            brings higher-energy directness ({pendingConfirmMode.subtitle}). Urgent safety cues always override tone.
          </p>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="ghost"
              className="min-h-[32px] px-2.5 text-xs"
              onClick={() => setPendingConfirmMode(null)}
            >
              Keep {activeMode}
            </Button>
            <Button
              size="sm"
              variant="clay"
              className="min-h-[32px] px-3 text-xs"
              onClick={() => {
                onSelectMode(pendingConfirmMode.id);
                setPendingConfirmMode(null);
                setMobileOpen(false);
              }}
            >
              Switch to {pendingConfirmMode.label}
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function hoveredObjOrSelected(hovered, selected) {
  return hovered || selected;
}
