"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Check, Copy, LogOut, PauseCircle, RotateCcw, Send, ShieldAlert, Trash2 } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { submitRehearsal } from "@/lib/api-client";
import { ErrorState, LoadingState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import { Input, Label, Textarea } from "@/components/ui/input";

const SCENARIOS = [
  {
    id: "work_boundary",
    label: "Work boundary",
    person: "manager",
    goal: "Set a clear boundary around after-hours messages.",
    feared: "That I am not committed enough.",
    intensity: 2,
    pastelClass: "pastel-card-blush",
  },
  {
    id: "academic_ask",
    label: "Academic extension",
    person: "professor",
    goal: "Ask calmly for a 2-day deadline extension while overwhelmed.",
    feared: "That they will think I am making excuses.",
    intensity: 2,
    pastelClass: "pastel-card-lilac",
  },
  {
    id: "family_expectation",
    label: "Family expectation",
    person: "parent",
    goal: "Express feeling pressured without shutting down.",
    feared: "Guilt-tripping or raised voices.",
    intensity: 4,
    pastelClass: "pastel-card-mint",
  },
  {
    id: "honest_friend",
    label: "Hard talk with friend",
    person: "close friend",
    goal: "Bring up feeling dismissed gently and clearly.",
    feared: "Making things awkward or losing the friendship.",
    intensity: 3,
    pastelClass: "pastel-card-sky",
  },
];

const DIFFICULTIES = [
  { value: 1, label: "Gentle" },
  { value: 2, label: "Calm" },
  { value: 3, label: "Realistic" },
  { value: 4, label: "Tense" },
  { value: 5, label: "High friction" },
];

export default function ConversationGymPage() {
  const router = useRouter();
  const { token, isAuthenticated, selectedProvider, setHelpOpen } = useAuth();

  const [scenarioId, setScenarioId] = useState("work_boundary");
  const [person, setPerson] = useState("manager");
  const [goal, setGoal] = useState("Set a clear boundary around after-hours messages.");
  const [fearedResponse, setFearedResponse] = useState("That I am not committed enough.");
  const [intensity, setIntensity] = useState(2);
  const [userMessage, setUserMessage] = useState("");
  const [coachPause, setCoachPause] = useState(false);
  const [exportPhrasing, setExportPhrasing] = useState(true);
  const [turns, setTurns] = useState([]);
  const [lastResult, setLastResult] = useState(null);
  const [copiedPhrase, setCopiedPhrase] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const applyScenario = (scenario) => {
    setScenarioId(scenario.id);
    setPerson(scenario.person);
    setGoal(scenario.goal);
    setFearedResponse(scenario.feared);
    setIntensity(scenario.intensity);
    setTurns([]);
    setLastResult(null);
    setError("");
  };

  const handleRestart = () => {
    setTurns([]);
    setLastResult(null);
    setUserMessage("");
    setError("");
    setCopiedPhrase("");
  };

  const handleDiscardAndExit = () => {
    handleRestart();
    router.push("/");
  };

  const handleCopyPhrase = async (phrase) => {
    try {
      await navigator.clipboard?.writeText(phrase);
      setCopiedPhrase(phrase);
      setTimeout(() => setCopiedPhrase(""), 2000);
    } catch {
      setUserMessage(phrase);
    }
  };

  const handlePractice = async (event) => {
    event.preventDefault();
    setError("");
    if (!isAuthenticated || !token) {
      setError("Sign in to rehearse live with the UNSAID backend.");
      return;
    }

    setLoading(true);
    try {
      const response = await submitRehearsal(token, {
        person: person.trim() || "someone close",
        goal: goal.trim() || "Express my boundary calmly.",
        emotional_intensity: intensity,
        feared_response: fearedResponse.trim() || null,
        user_message: userMessage.trim() || null,
        conversation_history: turns,
        coach_pause: coachPause,
        export_phrasing: exportPhrasing,
        provider: selectedProvider || null,
      });

      const nextTurns = [...turns];
      if (userMessage.trim()) {
        nextTurns.push({ role: "user", content: userMessage.trim() });
      }
      nextTurns.push({ role: "assistant", content: response.simulated_reply });
      setTurns(nextTurns);
      setLastResult(response);
      setUserMessage("");
      if (response.help_now) {
        setHelpOpen(true);
      }
    } catch (err) {
      setError(err?.message || "Rehearsal turn failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-10 py-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-6">
        <div>
          <p className="editorial-eyebrow text-[var(--warm-clay)]">
            Private Rehearsal Studio · Separate from Companion Personality
          </p>
          <h1 className="mt-2 font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-[52px]">
            Conversation Gym
          </h1>
          <p className="mt-2 max-w-2xl text-base text-[var(--text-secondary)]">
            Practice saying what matters before speaking aloud. Simulated lines explore possibilities — they cannot predict what a real person actually thinks or will do.
          </p>
        </div>

        <div className="flex items-center gap-4 text-xs">
          <button
            type="button"
            onClick={handleRestart}
            className="inline-flex items-center gap-1.5 text-[var(--text-secondary)] hover:text-[var(--foreground)]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Restart
          </button>
          <button
            type="button"
            onClick={handleDiscardAndExit}
            className="inline-flex items-center gap-1.5 text-[var(--warm-clay)] hover:underline"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Discard
          </button>
          <Link
            href="/"
            className="inline-flex items-center gap-1 text-[var(--text-muted)] hover:text-[var(--foreground)]"
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            Exit
          </Link>
        </div>
      </header>

      {/* Scenario Strip */}
      <div className="flex flex-wrap gap-3 sm:gap-5 border-b border-[var(--border-hairline)] pb-5">
        {SCENARIOS.map((sc) => {
          const active = scenarioId === sc.id;
          return (
            <button
              key={sc.id}
              type="button"
              onClick={() => applyScenario(sc)}
              aria-pressed={active}
              className={`pastel-doorway-card ${sc.pastelClass} border-b-2 pb-1.5 text-left transition-all ${
                active
                  ? "border-[var(--warm-clay)] text-[var(--foreground)] ring-1 ring-[var(--lavender)]/45"
                  : "border-transparent text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              }`}
            >
              <span className="pastel-card-title block font-editorial text-xl leading-tight">{sc.label}</span>
              <span className="pastel-card-sub text-sm text-[var(--text-secondary)]">Role: {sc.person}</span>
            </button>
          );
        })}
      </div>

      {error ? <ErrorState message={error} onRetry={() => setError("")} /> : null}

      <div className="grid gap-12 lg:grid-cols-[360px_1fr]">
        {/* Stage Setup */}
        <form onSubmit={handlePractice} className="space-y-5">
          <p className="editorial-eyebrow">Scenario &amp; role setup</p>

          <div className="space-y-1.5">
            <Label htmlFor="gym-person">Role of the other person</Label>
            <Input
              id="gym-person"
              value={person}
              onChange={(e) => {
                setScenarioId("custom");
                setPerson(e.target.value);
              }}
              required
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="gym-goal">What you hope to express</Label>
            <Input
              id="gym-goal"
              value={goal}
              onChange={(e) => {
                setScenarioId("custom");
                setGoal(e.target.value);
              }}
              required
            />
          </div>

          <div className="space-y-2">
            <p className="text-sm font-medium text-[var(--text-secondary)]">
              Rehearsal intensity
            </p>
            <div className="flex flex-wrap gap-2">
              {DIFFICULTIES.map((diff) => (
                <button
                  key={diff.value}
                  type="button"
                  onClick={() => setIntensity(diff.value)}
                  aria-pressed={intensity === diff.value}
                  className="pastel-option-pill pastel-pill-blush text-sm cursor-pointer"
                >
                  {diff.value} · {diff.label}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="gym-fear">Response you are bracing for (optional)</Label>
            <Input
              id="gym-fear"
              value={fearedResponse}
              onChange={(e) => setFearedResponse(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="gym-line">Line you want to try</Label>
            <Textarea
              id="gym-line"
              rows={3}
              value={userMessage}
              onChange={(e) => setUserMessage(e.target.value)}
              caretClassName="left-3.5 top-[15px]"
              idlePaddingClass="pl-6"
              placeholder="Write your opening line or response..."
              className="w-full rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] p-3.5 text-sm leading-relaxed text-[var(--foreground)] placeholder:text-[var(--text-muted)]"
            />
          </div>

          <div className="flex flex-wrap gap-3 text-sm">
            <button
              type="button"
              onClick={() => setCoachPause((p) => !p)}
              aria-pressed={coachPause}
              className="pastel-option-pill inline-flex items-center gap-1.5 cursor-pointer"
            >
              <PauseCircle className="h-3.5 w-3.5" aria-hidden="true" />
              Coach Pause {coachPause ? "ON" : "off"}
            </button>
            <button
              type="button"
              onClick={() => setExportPhrasing((p) => !p)}
              aria-pressed={exportPhrasing}
              className="pastel-option-pill pastel-pill-mint cursor-pointer"
            >
              Alternative phrasing {exportPhrasing ? "ON" : "off"}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button type="submit" disabled={loading} className="gap-2">
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              {loading ? "Running turn..." : turns.length > 0 ? "Practice next turn" : "Begin rehearsal"}
            </Button>
            {!isAuthenticated ? (
              <Link href="/auth" className="text-xs text-[var(--lavender)] hover:underline">
                Sign in to rehearse
              </Link>
            ) : null}
          </div>
        </form>

        {/* Studio Dialogue & Reflection Canvas */}
        <section className="space-y-7 border-t border-[var(--border-hairline)] pt-8 lg:border-l lg:border-t-0 lg:pl-10 lg:pt-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="editorial-eyebrow">
              Hypothetical Simulation · Session Memory Only
            </p>
            {lastResult?.inference_location ? (
              <span className="text-[11px] text-[var(--text-muted)]">
                {lastResult.inference_location === "cloud"
                  ? `Cloud · ${lastResult.provider_used}`
                  : lastResult.provider_used}
              </span>
            ) : null}
          </div>

          {loading ? <LoadingState title="Preparing hypothetical turn..." /> : null}

          {turns.length > 0 && !loading ? (
            <div className="max-h-80 space-y-5 overflow-y-auto pr-2">
              {turns.map((turn, idx) => (
                <div
                  key={`${turn.role}-${idx}`}
                  className={`border-l-2 py-1 pl-4 leading-relaxed ${
                    turn.role === "user"
                      ? "border-[var(--border-strong)] text-sm text-[var(--text-secondary)]"
                      : "border-[var(--warm-clay)]/70 text-base text-[var(--foreground)]"
                  }`}
                >
                  <p className="editorial-eyebrow text-[var(--warm-clay)]">
                    {turn.role === "user" ? "Your draft line" : `Hypothetical simulation (${person})`}
                  </p>
                  <p className="mt-1 whitespace-pre-wrap">{turn.content}</p>
                </div>
              ))}
            </div>
          ) : null}

          {lastResult?.help_now ? (
            <div className="flex items-center gap-2 border-l-2 border-[var(--warm-clay)] bg-[var(--status-urgent-bg)] p-4 text-xs">
              <ShieldAlert className="h-4 w-4 shrink-0 text-[var(--warm-clay)]" aria-hidden="true" />
              <button
                type="button"
                onClick={() => setHelpOpen(true)}
                className="font-medium text-[var(--warm-clay)] hover:underline"
              >
                Urgent safety boundary reached — open Help Now support →
              </button>
            </div>
          ) : null}

          {lastResult && !loading ? (
            <div className="space-y-6 border-t border-[var(--border-hairline)] pt-6">
              {lastResult.coach_feedback ? (
                <div className="pastel-composer-card rounded-[var(--radius-sm)] border border-[var(--border-hairline)] p-5 text-[15px] leading-relaxed text-[var(--foreground)]">
                  <p className="editorial-eyebrow text-[var(--lavender)]">Coach Pause Reflection</p>
                  <p className="mt-2">{lastResult.coach_feedback}</p>
                </div>
              ) : null}

              <div className="grid gap-6 sm:grid-cols-2">
                <div className="space-y-2 text-xs">
                  <p className="editorial-eyebrow text-[var(--sage)]">What is in your control</p>
                  <ul className="space-y-1.5 text-[var(--text-secondary)]">
                    {lastResult.what_i_can_control.map((item) => (
                      <li key={item}>· {item}</li>
                    ))}
                  </ul>
                </div>
                <div className="space-y-2 text-xs">
                  <p className="editorial-eyebrow">What lies outside your control</p>
                  <ul className="space-y-1.5 text-[var(--text-secondary)]">
                    {lastResult.what_i_cannot_control.map((item) => (
                      <li key={item}>· {item}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {lastResult.exportable_phrases?.length > 0 ? (
                <div className="space-y-3 text-xs">
                  <p className="editorial-eyebrow">Alternative phrasing (try or copy)</p>
                  <div className="grid gap-2.5">
                    {lastResult.exportable_phrases.map((phrase) => (
                      <div
                        key={phrase}
                        className="pastel-option-box flex flex-wrap items-center justify-between gap-3"
                      >
                        <button
                          type="button"
                          onClick={() => setUserMessage(phrase)}
                          className="flex-1 text-left text-sm text-[var(--text-secondary)] hover:text-[var(--foreground)]"
                        >
                          &ldquo;{phrase}&rdquo;
                        </button>
                        <button
                          type="button"
                          onClick={() => handleCopyPhrase(phrase)}
                          aria-label={`Copy phrasing: ${phrase}`}
                          className="inline-flex items-center gap-1 text-xs text-[var(--lavender)] hover:underline"
                        >
                          {copiedPhrase === phrase ? (
                            <>
                              <Check className="h-3.5 w-3.5 text-[var(--sage)]" aria-hidden="true" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                              Copy
                            </>
                          )}
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>
          ) : !loading && turns.length === 0 ? (
            <div className="py-12">
              <p className="font-editorial text-2xl text-[var(--text-secondary)]">
                Set the person and goal on the left, then begin whenever you feel ready.
              </p>
            </div>
          ) : null}
        </section>
      </div>
    </div>
  );
}
