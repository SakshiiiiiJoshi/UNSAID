"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ShieldAlert, Trash2 } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import {
  clearCheckInHistory,
  deleteCheckIn,
  fetchCheckIns,
  fetchWeeklyPatterns,
  submitCheckIn,
} from "@/lib/api-client";
import { EmptyState, ErrorState, LoadingState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";

const MIND_FIELDS = [
  {
    id: "heavy",
    label: "Heavy",
    tone: "Overcast twilight violet",
    swatch: "radial-gradient(circle at 35% 35%, #C8B8EC 0%, #5B4F78 65%, #22202B 100%)",
    color: "#B7A2E8",
    pastelClass: "pastel-card-lilac",
  },
  {
    id: "restless",
    label: "Restless",
    tone: "Wind-swept rose clay haze",
    swatch: "radial-gradient(circle at 35% 35%, #E7C2B6 0%, #9E6E61 65%, #2B2023 100%)",
    color: "#D6A99B",
    pastelClass: "pastel-card-blush",
  },
  {
    id: "numb",
    label: "Numb",
    tone: "Deep still mountain mist",
    swatch: "radial-gradient(circle at 35% 35%, #ACA8B8 0%, #524F5E 65%, #1D1C24 100%)",
    color: "#8E899B",
    pastelClass: "pastel-card-sky",
  },
  {
    id: "okay",
    label: "Steady / Okay",
    tone: "Soft botanical sage clearing",
    swatch: "radial-gradient(circle at 35% 35%, #D0DFC5 0%, #6A8261 65%, #1D251E 100%)",
    color: "#B5C9A7",
    pastelClass: "pastel-card-mint",
  },
];

const BODY_OPTIONS = ["tight", "shaky", "nauseous", "tired", "okay"];
const NEED_OPTIONS = ["comfort", "clarity", "action", "company", "space"];
const SAFETY_OPTIONS = [
  { id: "safe", label: "Safe right now" },
  { id: "unsure", label: "Unsure" },
  { id: "unsafe", label: "Unsafe" },
];
const DATE_RANGES = [7, 14, 30, 90];

export default function CheckInPage() {
  const { token, isAuthenticated, user, setHelpOpen } = useAuth();
  const [mind, setMind] = useState("heavy");
  const [body, setBody] = useState("tired");
  const [need, setNeed] = useState("comfort");
  const [safety, setSafety] = useState("safe");
  const [note, setNote] = useState("");
  const [allowPersistence, setAllowPersistence] = useState(false);

  const [daysRange, setDaysRange] = useState(7);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [patterns, setPatterns] = useState(null);
  const [history, setHistory] = useState([]);
  const [loadingPatterns, setLoadingPatterns] = useState(false);
  const [error, setError] = useState("");

  const loadAuthorizedWeather = useCallback(async () => {
    if (!isAuthenticated) return;
    setLoadingPatterns(true);
    try {
      const [patternData, checkInRows] = await Promise.all([
        fetchWeeklyPatterns(token, daysRange),
        fetchCheckIns(token, 50),
      ]);
      setPatterns(patternData);
      setHistory(checkInRows || []);
    } catch {
      // Gracefully keep UI open when server check-in storage is disabled.
    } finally {
      setLoadingPatterns(false);
    }
  }, [daysRange, isAuthenticated, token]);

  useEffect(() => {
    loadAuthorizedWeather();
  }, [loadAuthorizedWeather]);

  const handleDiscardDraft = () => {
    setMind("heavy");
    setBody("tired");
    setNeed("comfort");
    setSafety("safe");
    setNote("");
    setAllowPersistence(false);
    setResult(null);
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (safety === "unsafe") {
      setHelpOpen(true);
    }

    if (!isAuthenticated) {
      setError("Sign in to submit check-ins to your backend. Help Now stays open anytime.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await submitCheckIn(token, {
        mind,
        body,
        need,
        safety,
        note: note.trim() || null,
        allow_persistence: allowPersistence,
      });
      setResult(response);
      if (response.help_now) {
        setHelpOpen(true);
      }
      await loadAuthorizedWeather();
    } catch (err) {
      setError(err?.message || "Could not complete check-in.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteRow = async (id) => {
    if (!isAuthenticated) return;
    try {
      await deleteCheckIn(token, id);
      await loadAuthorizedWeather();
    } catch (err) {
      setError(err?.message || "Could not remove check-in.");
    }
  };

  const handleClearHistory = async () => {
    if (!isAuthenticated) return;
    try {
      await clearCheckInHistory(token);
      setHistory([]);
      await loadAuthorizedWeather();
    } catch (err) {
      setError(err?.message || "Could not clear check-in history.");
    }
  };

  // Filter stored rows strictly to the user-selected date window
  const cutoffMs = Date.now() - daysRange * 24 * 60 * 60 * 1000;
  const windowedHistory = history.filter((row) => {
    const ts = Date.parse(row.created_at);
    return Number.isNaN(ts) ? true : ts >= cutoffMs;
  });

  const countsByMind = MIND_FIELDS.map((field) => ({
    ...field,
    count: windowedHistory.filter((r) => r.mind === field.id).length,
  }));

  return (
    <div className="mx-auto max-w-5xl space-y-14 py-6">
      {/* SECTION 1: EMOTIONAL CHECK-IN */}
      <section aria-labelledby="checkin-heading" className="space-y-8">
        <header className="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-6">
          <div>
            <p className="editorial-eyebrow text-[var(--sage)]">
              Self-Reported Snapshot · Zero Grades or Streaks
            </p>
            <h1
              id="checkin-heading"
              className="mt-2 font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-[52px]"
            >
              Emotional Check-in
            </h1>
            <p className="mt-2 max-w-2xl text-base text-[var(--text-secondary)]">
              Notice how the moment feels using abstract colour and sensation. Saving is always optional and off by default.
            </p>
          </div>
          <button
            type="button"
            onClick={handleDiscardDraft}
            className="inline-flex items-center gap-1.5 text-xs text-[var(--warm-clay)] hover:underline"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Discard check-in
          </button>
        </header>

        {error ? <ErrorState message={error} onRetry={() => setError("")} /> : null}

        <form onSubmit={handleSubmit} className="space-y-8">
          {/* Abstract Colour Fields for Mind State */}
          <div className="space-y-3">
            <p className="editorial-eyebrow">Mind atmosphere</p>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4" role="radiogroup" aria-label="Mind state">
              {MIND_FIELDS.map((field) => {
                const selected = mind === field.id;
                return (
                  <button
                    key={field.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setMind(field.id)}
                    className={`${field.pastelClass} group flex flex-col items-start gap-3 rounded-[var(--radius-md)] border p-4 text-left transition-all ${
                      selected
                        ? "border-[var(--lavender)] bg-[var(--surface-elevated)] ring-2 ring-[var(--lavender)]/70"
                        : "border-[var(--border-hairline)] bg-[var(--surface)]/70 hover:bg-[var(--surface-elevated)]"
                    }`}
                  >
                    <span
                      aria-hidden="true"
                      className="h-10 w-10 rounded-full transition-transform duration-500 group-hover:scale-105"
                      style={{ background: field.swatch }}
                    />
                    <div>
                      <p className="pastel-card-title font-editorial text-xl text-[var(--foreground)]">
                        {field.label}
                      </p>
                      <p className="pastel-card-sub text-sm text-[var(--text-secondary)]">{field.tone}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid gap-8 sm:grid-cols-2">
            <WordScale label="Body sensation" options={BODY_OPTIONS} value={body} onChange={setBody} />
            <WordScale label="What feels helpful" options={NEED_OPTIONS} value={need} onChange={setNeed} />
          </div>

          <div className="space-y-2.5">
            <p className="editorial-eyebrow">How safe do you feel right now?</p>
            <div className="flex flex-wrap gap-3">
              {SAFETY_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setSafety(opt.id)}
                  aria-pressed={safety === opt.id}
                  className={`pastel-option-pill ${
                    opt.id === "unsafe" ? "pastel-pill-blush" : "pastel-pill-mint"
                  } text-sm cursor-pointer`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="max-w-xl space-y-1.5">
            <Label htmlFor="checkin-note">Optional context note</Label>
            <Input
              id="checkin-note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="A brief note on context if helpful..."
              maxLength={450}
            />
          </div>

          <label className="flex max-w-2xl cursor-pointer items-start gap-3 border-l border-[var(--border-strong)] pl-4 text-sm leading-relaxed text-[var(--text-secondary)]">
            <input
              type="checkbox"
              checked={allowPersistence}
              onChange={(e) => setAllowPersistence(e.target.checked)}
              className="mt-0.5"
            />
            <span>
              <strong className="text-[var(--foreground)]">
                I explicitly want to save this check-in to Pattern Weather
              </strong>{" "}
              (leave unchecked to keep this turn transient; backend plaintext storage only occurs when server policy and account settings agree).
            </span>
          </label>

          <div className="flex flex-wrap items-center gap-4">
            <Button type="submit" variant="sage" disabled={submitting}>
              {submitting ? "Noting..." : allowPersistence ? "Save authorized check-in" : "Submit without saving"}
            </Button>
            {!isAuthenticated ? (
              <Link href="/auth" className="text-xs text-[var(--lavender)] hover:underline">
                Sign in to connect backend
              </Link>
            ) : null}
          </div>

          {result ? (
            <div className="border-l-2 border-[var(--sage)] bg-[var(--status-success-bg)] px-4 py-3 text-sm">
              <p className="font-medium text-[var(--foreground)]">
                Recorded: {result.mind} · {result.body} · seeking {result.need}.
              </p>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                {result.persisted
                  ? "Stored under your explicit permission."
                  : "Not saved on server (persisted: false)."}
              </p>
              {result.help_now ? (
                <button
                  type="button"
                  onClick={() => setHelpOpen(true)}
                  className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--warm-clay)] hover:underline"
                >
                  <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                  Open Help Now support resources
                </button>
              ) : null}
            </div>
          ) : null}
        </form>
      </section>

      {/* SECTION 2: PATTERN WEATHER */}
      <section
        id="patterns"
        aria-labelledby="pattern-weather-heading"
        className="space-y-8 border-t border-[var(--border-hairline)] pt-12"
      >
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="editorial-eyebrow text-[var(--lavender)]">
              Authorized Check-in History Only · Non-Diagnostic
            </p>
            <h2
              id="pattern-weather-heading"
              className="mt-1 font-editorial text-4xl text-[var(--foreground)]"
            >
              Pattern Weather
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-sm">
            <div role="group" aria-label="Pattern history window" className="flex items-center gap-2">
              {DATE_RANGES.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDaysRange(d)}
                  aria-pressed={daysRange === d}
                  className="pastel-option-pill cursor-pointer text-sm"
                >
                  {d}d
                </button>
              ))}
            </div>
            {isAuthenticated && history.length > 0 ? (
              <button
                type="button"
                onClick={handleClearHistory}
                className="inline-flex items-center gap-1 text-[var(--warm-clay)] hover:underline"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Delete all history
              </button>
            ) : null}
          </div>
        </div>

        {loadingPatterns ? <LoadingState title="Reading recorded check-in history..." /> : null}

        {!isAuthenticated ? (
          <EmptyState
            title="Sign in to view authorized Pattern Weather"
            description="Only check-ins saved with your permission appear here. Nothing is predicted or diagnosed."
          />
        ) : !patterns?.tracking_enabled || (user && !user.checkin_tracking_enabled) ? (
          <EmptyState
            title="Check-in tracking is currently paused"
            description="Account tracking is off in Settings. Your private momentary check-ins stay unstored."
          />
        ) : windowedHistory.length === 0 && (!patterns?.patterns || patterns.patterns.length === 0) ? (
          <EmptyState
            title={`No saved check-ins in the last ${daysRange} days`}
            description="Pattern Weather stays empty until you explicitly authorize saving check-ins (and backend plaintext persistence is enabled)."
          />
        ) : (
          <div className="space-y-8">
            <PatternWeatherLandscape
              countsByMind={countsByMind}
              totalCount={windowedHistory.length}
              daysRange={daysRange}
            />

            {patterns?.patterns?.length > 0 ? (
              <div className="grid gap-3">
                {patterns.patterns.map((card) => (
                  <div key={card.title} className="pastel-option-box">
                    <div className="flex items-baseline justify-between gap-2">
                      <p className="font-editorial text-2xl text-[var(--foreground)]">{card.title}</p>
                      <span className="text-xs text-[var(--text-muted)]">
                        {card.count} check-in{card.count === 1 ? "" : "s"}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-[var(--text-secondary)]">{card.observation}</p>
                  </div>
                ))}
              </div>
            ) : null}

            {/* Minimal Accessible Timeline of Recorded Entries */}
            {windowedHistory.length > 0 ? (
              <div className="space-y-3">
                <p className="editorial-eyebrow">Recorded timeline ({windowedHistory.length})</p>
                <div className="grid gap-2.5">
                  {windowedHistory.map((row) => (
                    <div
                      key={row.id}
                      className="pastel-option-box flex items-center justify-between gap-4 text-sm"
                    >
                      <div className="space-y-0.5">
                        <p className="font-medium capitalize text-[var(--foreground)]">
                          {row.mind} · body {row.body} · sought {row.need}
                        </p>
                        <p className="text-[var(--text-secondary)]">
                          {new Date(row.created_at).toLocaleDateString()}
                          {row.note ? ` — "${row.note}"` : ""}
                        </p>
                      </div>
                      <button
                        type="button"
                        aria-label={`Delete check-in ${row.id}`}
                        onClick={() => handleDeleteRow(row.id)}
                        className="p-1.5 text-[var(--text-muted)] hover:text-[var(--warm-clay)]"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        )}
      </section>
    </div>
  );
}

/**
 * Abstract Misty Contour Mountain Visualization inspired by uploaded landscape references.
 * Driven strictly by real recorded check-in frequencies (never diagnoses or predicts).
 */
function PatternWeatherLandscape({ countsByMind, totalCount, daysRange }) {
  const safeTotal = Math.max(1, totalCount);
  const ratio = (id) => (countsByMind.find((c) => c.id === id)?.count || 0) / safeTotal;

  const heavyOpacity = 0.22 + ratio("heavy") * 0.58;
  const restlessOpacity = 0.22 + ratio("restless") * 0.58;
  const numbOpacity = 0.25 + ratio("numb") * 0.52;
  const okayOpacity = 0.24 + ratio("okay") * 0.56;

  return (
    <figure className="pastel-composer-card overflow-hidden rounded-[var(--radius-md)] border border-[var(--border-hairline)] shadow-[var(--shadow-ambient)]">
      <div className="relative h-56 w-full overflow-hidden">
        <svg
          viewBox="0 0 720 240"
          className="h-full w-full"
          preserveAspectRatio="none"
          role="img"
          aria-label={`Mountain contour visualization of ${totalCount} recorded check-ins over ${daysRange} days: ${countsByMind
            .map((c) => `${c.label} ${c.count}`)
            .join(", ")}`}
        >
          <defs>
            <linearGradient id="pwSky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--pw-sky-top)" />
              <stop offset="55%" stopColor="var(--pw-sky-mid)" stopOpacity="0.72" />
              <stop offset="100%" stopColor="var(--pw-sky-bot)" />
            </linearGradient>
            <linearGradient id="pwWarmGlow" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="var(--warm-clay)" stopOpacity={restlessOpacity} />
              <stop offset="100%" stopColor="var(--lavender)" stopOpacity={heavyOpacity} />
            </linearGradient>
          </defs>

          <rect x="0" y="0" width="720" height="240" fill="url(#pwSky)" />

          {/* Soft twilight moon reflecting okay/clearing proportion */}
          <circle
            cx="610"
            cy="56"
            r="20"
            fill="var(--pw-moon)"
            fillOpacity={0.28 + ratio("okay") * 0.45}
          />

          {/* Distant Heather Ridge (Heavy — Lavender) */}
          <path
            d="M0 120 Q110 72 240 112 T480 94 T720 118 L720 240 L0 240 Z"
            fill="var(--lavender)"
            fillOpacity={heavyOpacity}
          />

          {/* Dusk Peach Contours (Restless — Rose Clay) */}
          <path
            d="M0 154 Q165 110 330 148 T720 132 L720 240 L0 240 Z"
            fill="url(#pwWarmGlow)"
          />

          {/* Quiet Valley Fog (Numb — Muted Slate) */}
          <path
            d="M0 182 Q210 146 420 178 T720 164 L720 240 L0 240 Z"
            fill="var(--pw-fog)"
            fillOpacity={numbOpacity}
          />

          {/* Grounding Botanical Foothill (Steady/Okay — Sage) */}
          <path
            d="M0 206 Q190 176 390 202 T720 192 L720 240 L0 240 Z"
            fill="var(--sage)"
            fillOpacity={okayOpacity}
          />
        </svg>
      </div>

      <figcaption className="space-y-4 p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
          <p className="font-editorial text-2xl text-[var(--foreground)]">
            {totalCount} authorized check-in{totalCount === 1 ? "" : "s"} in the past {daysRange} days
          </p>
          <span className="text-xs text-[var(--text-muted)]">
            Descriptive visual only · Not a diagnosis or prediction
          </span>
        </div>

        {/* Visual Representation Guide & Accessible Counts */}
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {countsByMind.map((item) => (
            <div key={item.id} className="space-y-1">
              <div className="flex items-center gap-2">
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: item.color }}
                />
                <span className="text-sm font-medium text-[var(--foreground)]">{item.label}</span>
              </div>
              <p className="font-editorial text-2xl text-[var(--foreground)]">{item.count}</p>
              <p className="text-xs text-[var(--text-secondary)]">{item.tone}</p>
            </div>
          ))}
        </div>
      </figcaption>
    </figure>
  );
}

function WordScale({ label, options, value, onChange }) {
  return (
    <div className="space-y-3">
      <p className="editorial-eyebrow">{label}</p>
      <div className="flex flex-wrap gap-2.5">
        {options.map((opt) => (
          <button
            key={opt}
            type="button"
            onClick={() => onChange(opt)}
            aria-pressed={value === opt}
            className="pastel-option-pill min-h-[36px] text-sm capitalize cursor-pointer"
          >
            {opt}
          </button>
        ))}
      </div>
    </div>
  );
}
