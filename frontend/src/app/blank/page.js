"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, ArrowRight, RotateCcw, SkipForward, Trash2, Wind, X } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { fetchBlankStarter, submitBlankAction } from "@/lib/api-client";
import { ErrorState, LoadingState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import { Input, Label, Textarea } from "@/components/ui/input";

const TOOLS = [
  { id: "one_question", label: "Ask one gentle question", pastelClass: "pastel-card-blush" },
  { id: "body_first", label: "Start with my body", pastelClass: "pastel-card-lilac" },
  { id: "give_options", label: "Offer small options", pastelClass: "pastel-card-mint" },
  { id: "say_it_for_me", label: "Draft words for me", pastelClass: "pastel-card-sky" },
  { id: "stay_with_me", label: "Just stay with me", pastelClass: "pastel-card-butter" },
];

const SENSATIONS = [
  "heavy",
  "foggy",
  "restless",
  "numb",
  "tight chest",
  "tired",
  "unsure why",
];

const LOCAL_PREVIEW_DECK = {
  prompt: "Take your time. When words feel far away, you can point to one tiny anchor or stay quiet.",
  options: [
    { id: "opt-1", label: "Heavy", text: "My chest feels heavy and I am tired of holding it together." },
    { id: "opt-2", label: "Numb", text: "I feel blank or disconnected, and nothing specific comes out." },
    { id: "opt-3", label: "Company", text: "I do not want advice yet — I just want a quiet room." },
  ],
};

export default function BlankModePage() {
  const router = useRouter();
  const { token, isAuthenticated, selectedProvider, setHelpOpen } = useAuth();

  // Manageable one-step-at-a-time progression: 0 (sensation) -> 1 (tool/words) -> 2 (editable page)
  const [step, setStep] = useState(0);
  const [starter, setStarter] = useState(LOCAL_PREVIEW_DECK);
  const [selectedSensations, setSelectedSensations] = useState([]);
  const [fragment, setFragment] = useState("");
  const [tonePreference, setTonePreference] = useState("short");
  const [activeTool, setActiveTool] = useState("one_question");
  const [result, setResult] = useState(null);
  const [editableDraft, setEditableDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isAuthenticated || !token) {
      setStarter(LOCAL_PREVIEW_DECK);
      return;
    }
    let active = true;
    fetchBlankStarter(token)
      .then((data) => {
        if (active && data) setStarter(data);
      })
      .catch(() => {
        // Keep starter fallback gracefully if unreachable.
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated, token]);

  const toggleSensation = (word) => {
    setSelectedSensations((prev) =>
      prev.includes(word) ? prev.filter((w) => w !== word) : [...prev, word]
    );
  };

  const runTool = async (toolId) => {
    setActiveTool(toolId);
    setError("");
    const combinedFragment = [selectedSensations.join(", "), fragment.trim()]
      .filter(Boolean)
      .join(" — ");

    if (!isAuthenticated || !token) {
      const offlinePrompt =
        toolId === "stay_with_me"
          ? "You do not have to write a single word. Breathe slowly; stay as long as feels steady."
          : LOCAL_PREVIEW_DECK.prompt;
      setResult({
        tool: toolId,
        prompt: offlinePrompt,
        options: LOCAL_PREVIEW_DECK.options,
        grounding_cue: "Unclench your jaw and let your shoulders settle downward.",
        inference_location: "local_fallback",
        provider_used: "offline_preview",
      });
      setEditableDraft(LOCAL_PREVIEW_DECK.options[0].text);
      setStep(2);
      return;
    }

    setLoading(true);
    try {
      const response = await submitBlankAction(token, {
        tool: toolId,
        fragment: combinedFragment || null,
        tone_preference: tonePreference,
        stay_with_me: toolId === "stay_with_me",
        provider: selectedProvider || null,
      });
      setResult(response);
      if (response.help_now) {
        setHelpOpen(true);
      }
      if (response.options?.length > 0) {
        setEditableDraft(response.options[0].text);
      } else if (response.prompt) {
        setEditableDraft(response.prompt);
      }
      setStep(2);
    } catch (err) {
      setError(err?.message || "Blank Mode request failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleRestart = () => {
    setSelectedSensations([]);
    setFragment("");
    setResult(null);
    setEditableDraft("");
    setError("");
    setStep(0);
  };

  const handleDiscardAndExit = () => {
    handleRestart();
    router.push("/");
  };

  const handleContinueToChat = () => {
    const text = editableDraft.trim() || fragment.trim() || selectedSensations.join(", ");
    const qs = text ? `?prefill=${encodeURIComponent(text)}` : "";
    router.push(`/${qs}`);
  };

  return (
    <div className="mx-auto max-w-5xl py-6">
      {/* Minimal Notebook Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border-hairline)] pb-4 text-sm">
        <div className="flex items-center gap-4">
          {step > 0 ? (
            <button
              type="button"
              onClick={() => setStep((s) => Math.max(0, s - 1))}
              className="inline-flex items-center gap-1.5 text-[var(--text-secondary)] hover:text-[var(--foreground)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back
            </button>
          ) : null}
          <span className="editorial-eyebrow text-[var(--lavender)]">
            Unfinished Journal · {isAuthenticated ? "Live" : "Offline Preview"}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <button
            type="button"
            onClick={handleRestart}
            className="inline-flex items-center gap-1 text-[var(--text-secondary)] hover:text-[var(--foreground)]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Restart
          </button>
          <button
            type="button"
            onClick={handleDiscardAndExit}
            className="inline-flex items-center gap-1 text-[var(--warm-clay)] hover:underline"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Discard
          </button>
          <Link
            href="/"
            className="inline-flex items-center gap-1 text-[var(--text-muted)] hover:text-[var(--foreground)]"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            Exit
          </Link>
        </div>
      </div>

      {/* Literary Spread with Non-Intrusive Botanical Line Art */}
      <div className="mt-10 grid gap-12 lg:grid-cols-[1fr_240px] lg:items-start">
        <div className="space-y-8">
          <header className="space-y-2.5">
            <h1 className="font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-[50px]">
              Sometimes, words don&apos;t come easily.
            </h1>
            <p className="text-base text-[var(--text-secondary)]">
              We can start somewhere smaller.
            </p>
          </header>

          {error ? <ErrorState message={error} onRetry={() => setError("")} /> : null}

          {/* Step 0: Optional Sensation Naming (Skip anytime) */}
          {step === 0 ? (
            <section className="space-y-6 border-t border-[var(--border-hairline)] pt-7">
              <div className="space-y-1">
                <p className="font-editorial text-2xl text-[var(--foreground)]">
                  Does any quiet word feel close to right now?
                </p>
                <p className="text-sm text-[var(--text-secondary)]">
                  Optional — skip anything that doesn&apos;t fit.
                </p>
              </div>

              <div className="flex flex-wrap gap-2.5" role="group" aria-label="Optional feeling words">
                {SENSATIONS.map((word) => {
                  const active = selectedSensations.includes(word);
                  return (
                    <button
                      key={word}
                      type="button"
                      onClick={() => toggleSensation(word)}
                      aria-pressed={active}
                      className="pastel-option-pill text-base capitalize cursor-pointer"
                    >
                      {word}
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Button type="button" onClick={() => setStep(1)} className="gap-2">
                  Continue
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="inline-flex items-center gap-1.5 text-sm text-[var(--text-secondary)] hover:text-[var(--foreground)]"
                >
                  <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
                  Skip step
                </button>
              </div>
            </section>
          ) : null}

          {/* Step 1: Choose Gentle Entry Tool */}
          {step === 1 ? (
            <section className="space-y-6 border-t border-[var(--border-hairline)] pt-7">
              <div className="space-y-1">
                <p className="font-editorial text-2xl text-[var(--foreground)]">
                  How should the page respond?
                </p>
                <p className="text-sm text-[var(--text-secondary)]">
                  Nothing is saved unless you bring it into chat yourself.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-[1fr_190px]">
                <div className="space-y-1.5">
                  <Label htmlFor="blank-fragment">Loose words or fragment (optional)</Label>
                  <Input
                    id="blank-fragment"
                    value={fragment}
                    onChange={(e) => setFragment(e.target.value)}
                    placeholder="e.g. tired, quiet, too loud inside..."
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="blank-tone">Suggested phrasing tone</Label>
                  <select
                    id="blank-tone"
                    value={tonePreference}
                    onChange={(e) => setTonePreference(e.target.value)}
                    className="min-h-[46px] w-full rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] px-3 text-sm text-[var(--foreground)]"
                  >
                    <option value="short">Short &amp; simple</option>
                    <option value="honest">Quiet &amp; honest</option>
                    <option value="boundary">Gentle boundary</option>
                    <option value="formal">Clear / formal</option>
                    <option value="affectionate">Warm / close</option>
                  </select>
                </div>
              </div>

              {loading ? (
                <LoadingState title="Opening a gentle page..." />
              ) : (
                <div className="pastel-doorway-list divide-y divide-[var(--border-hairline)] border-t border-b border-[var(--border-hairline)]">
                  {TOOLS.map((tool) => (
                    <button
                      key={tool.id}
                      type="button"
                      onClick={() => runTool(tool.id)}
                      className={`pastel-doorway-card ${tool.pastelClass} flex w-full items-center justify-between py-3.5 text-left text-[15px] transition-colors hover:text-[var(--lavender)]`}
                    >
                      <span className={`pastel-card-title ${activeTool === tool.id ? "text-[var(--lavender)] font-medium" : "text-[var(--foreground)]"}`}>
                        {tool.label}
                      </span>
                      <ArrowRight className="h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
                    </button>
                  ))}
                </div>
              )}

              <button
                type="button"
                onClick={() => setStep(2)}
                className="inline-flex items-center gap-1.5 text-sm text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              >
                <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
                Skip straight to blank page
              </button>
            </section>
          ) : null}

          {/* Step 2: Editable Expression Page & Optional Handoff */}
          {step === 2 ? (
            <section className="space-y-6 border-t border-[var(--border-hairline)] pt-7">
              <div className="space-y-2">
                <p className="font-editorial text-2xl leading-relaxed text-[var(--foreground)]">
                  {result?.prompt || starter.prompt}
                </p>
                {result?.grounding_cue ? (
                  <p className="flex items-start gap-2.5 border-l-2 border-[var(--sage)] pl-4 text-sm text-[var(--text-secondary)]">
                    <Wind className="mt-0.5 h-4 w-4 shrink-0 text-[var(--sage)]" aria-hidden="true" />
                    <span>{result.grounding_cue}</span>
                  </p>
                ) : null}
              </div>

              {(result?.options || starter.options || []).length > 0 ? (
                <div className="space-y-3">
                  <p className="editorial-eyebrow">Tap a gentle starting phrase to edit</p>
                  <div className="grid gap-3">
                    {(result?.options || starter.options).map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => setEditableDraft(opt.text)}
                        className="pastel-option-box block w-full text-left cursor-pointer"
                      >
                        <span className="editorial-eyebrow text-[var(--lavender)]">{opt.label}</span>
                        <span className="mt-1 block text-sm text-[var(--text-secondary)]">
                          {opt.text}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}

              <div className="space-y-2">
                <Label htmlFor="blank-editable-draft">Edit or discard freely</Label>
                <Textarea
                  id="blank-editable-draft"
                  rows={4}
                  value={editableDraft}
                  onChange={(e) => setEditableDraft(e.target.value)}
                  placeholder="Shape a sentence here if you want, or leave the page blank..."
                  className="pastel-composer-card w-full rounded-[20px] border border-[var(--border-hairline)] p-4 text-base leading-relaxed text-[var(--foreground)] placeholder:text-[var(--text-muted)]"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
                <button
                  type="button"
                  onClick={() => setEditableDraft("")}
                  className="text-sm text-[var(--text-secondary)] hover:text-[var(--warm-clay)]"
                >
                  Clear draft
                </button>
                <Button type="button" onClick={handleContinueToChat} className="gap-2">
                  <span>Bring into Companion Chat</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </section>
          ) : null}
        </div>

        {/* Quiet Botanical Line-Art Margin (Never obstructs text) */}
        <aside aria-hidden="true" className="hidden lg:block pt-8 opacity-75">
          <BotanicalJournalSketch />
        </aside>
      </div>
    </div>
  );
}

function BotanicalJournalSketch() {
  return (
    <svg viewBox="0 0 240 340" className="w-full" fill="none">
      {/* Whisper stems & delicate ivory chalk flora inspired by uploaded references */}
      <g stroke="var(--foreground)" strokeLinecap="round" strokeLinejoin="round">
        {/* Main curved poppy-like stem */}
        <path
          d="M 168 318 C 160 250, 178 190, 152 126 C 142 98, 148 70, 134 48"
          strokeOpacity="0.32"
          strokeWidth="1.25"
        />
        <path
          d="M 116 40 C 122 22, 148 22, 154 42 C 146 58, 122 58, 116 40 Z"
          strokeOpacity="0.38"
          strokeWidth="1.1"
        />
        <path d="M 124 38 C 132 45, 140 44, 146 36" strokeOpacity="0.22" strokeWidth="0.9" />

        {/* Secondary fine twig with buds */}
        <path
          d="M 102 312 C 110 255, 92 212, 118 158 C 128 138, 122 115, 136 96"
          strokeOpacity="0.26"
          strokeWidth="1"
        />
        <path d="M 118 158 L 96 138" strokeOpacity="0.22" strokeWidth="0.9" />
        <path d="M 126 132 L 104 114" strokeOpacity="0.22" strokeWidth="0.9" />
        <circle cx="94" cy="136" r="2.5" strokeOpacity="0.32" strokeWidth="0.9" />
        <circle cx="102" cy="112" r="2" strokeOpacity="0.3" strokeWidth="0.9" />
        <circle cx="137" cy="94" r="2.5" strokeOpacity="0.32" strokeWidth="0.9" />

        {/* Left lavender leaf sprig */}
        <path
          d="M 58 310 C 56 260, 66 196, 62 122"
          stroke="var(--lavender)"
          strokeOpacity="0.44"
          strokeWidth="1.2"
        />
        <ellipse
          cx="46"
          cy="194"
          rx="14"
          ry="5.5"
          transform="rotate(-32 46 194)"
          stroke="var(--lavender)"
          strokeOpacity="0.34"
          strokeWidth="1"
        />
        <ellipse
          cx="76"
          cy="176"
          rx="14"
          ry="5.5"
          transform="rotate(28 76 176)"
          stroke="var(--lavender)"
          strokeOpacity="0.34"
          strokeWidth="1"
        />
        <ellipse
          cx="48"
          cy="148"
          rx="12"
          ry="5"
          transform="rotate(-28 48 148)"
          stroke="var(--lavender)"
          strokeOpacity="0.32"
          strokeWidth="1"
        />
        <ellipse
          cx="75"
          cy="132"
          rx="12"
          ry="5"
          transform="rotate(26 75 132)"
          stroke="var(--lavender)"
          strokeOpacity="0.32"
          strokeWidth="1"
        />

        {/* Floating quiet breathing circles */}
        <circle cx="96" cy="64" r="5" strokeOpacity="0.22" strokeWidth="0.9" />
        <circle cx="196" cy="144" r="4" strokeOpacity="0.22" strokeWidth="0.9" />
        <circle cx="38" cy="252" r="4.5" stroke="var(--warm-clay)" strokeOpacity="0.32" strokeWidth="0.9" />
      </g>
    </svg>
  );
}
