"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Eye, EyeOff, Lock, ShieldCheck } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { UnspokenOrbit } from "@/components/unspoken-orbit";
import { ErrorState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";

function validateUsername(value) {
  const trimmed = value.trim();
  if (!trimmed) return "Please enter a username (at least 3 characters).";
  if (trimmed.length < 3) return "Username must be at least 3 characters long.";
  if (trimmed.length > 50) return "Username must be 50 characters or fewer.";
  return "";
}

function validatePassword(value) {
  if (!value) return "Please enter a password (at least 8 characters).";
  if (value.length < 8) return "Password must be at least 8 characters long.";
  if (value.length > 128) return "Password must be 128 characters or fewer.";
  return "";
}

export function AuthScreen({ redirectTo = null }) {
  const router = useRouter();
  const {
    login,
    register,
    isAuthenticated,
    user,
    logout,
    atmosphereMode,
    reduceMotion,
    setHelpOpen,
  } = useAuth();

  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({ username: "", password: "" });
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const usernameRef = useRef(null);
  const passwordRef = useRef(null);

  const handleUsernameBlur = () => {
    setFieldErrors((prev) => ({ ...prev, username: validateUsername(username) }));
  };

  const handlePasswordBlur = () => {
    setFieldErrors((prev) => ({ ...prev, password: validatePassword(password) }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError("");

    const uErr = validateUsername(username);
    const pErr = validatePassword(password);
    setFieldErrors({ username: uErr, password: pErr });

    if (uErr) {
      usernameRef.current?.focus();
      return;
    }
    if (pErr) {
      passwordRef.current?.focus();
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "register") {
        await register(username.trim(), password);
      } else {
        await login(username.trim(), password);
      }
      if (redirectTo) {
        router.push(redirectTo);
      }
    } catch (err) {
      const msg = err?.message || "Authentication could not be completed.";
      if (err?.status === 409 && mode === "register") {
        setMode("login");
        setSubmitError(
          "An account with that username already exists — switched you to Sign in below."
        );
      } else if (err?.status === 401 && mode === "login") {
        setSubmitError(
          `${msg}. If you haven't created an account yet, tap "Create account" above first.`
        );
      } else {
        setSubmitError(msg);
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (isAuthenticated && user) {
    return (
      <div className="mx-auto max-w-lg py-10 space-y-6 text-center">
        <UnspokenOrbit
          size="compact"
          mode={atmosphereMode}
          state="ready"
          reduceMotion={reduceMotion}
        />
        <p className="editorial-eyebrow text-[var(--sage)]">Signed in</p>
        <h1 className="font-editorial text-4xl text-[var(--foreground)]">
          Welcome back, {user.username}
        </h1>
        <p className="text-sm text-[var(--text-secondary)]">
          You stay signed in on this browser until you click Sign out. Active chats remain temporary unless you save them.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Button asChild>
            <Link href="/">Enter Quiet Room</Link>
          </Button>
          <Button variant="outline" onClick={logout}>
            Sign out
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md space-y-7 py-4 sm:py-6">
      <div className="text-center">
        <UnspokenOrbit
          size="compact"
          mode={atmosphereMode}
          state={username || password ? "typing" : "idle"}
          reduceMotion={reduceMotion}
        />
        <p className="mt-2 editorial-eyebrow text-[var(--lavender)]">Private Space Access</p>
        <h1 className="mt-2 font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-5xl">
          {mode === "login" ? "Sign in to UNSAID" : "Create your space"}
        </h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Pick a username and password — no email address or real name needed.
        </p>
      </div>

      <div
        role="tablist"
        aria-label="Authentication mode"
        className="flex justify-center gap-3"
      >
        <button
          type="button"
          role="tab"
          aria-selected={mode === "login"}
          onClick={() => {
            setMode("login");
            setSubmitError("");
          }}
          className="pastel-option-pill text-sm font-medium cursor-pointer"
        >
          Sign in
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === "register"}
          onClick={() => {
            setMode("register");
            setSubmitError("");
          }}
          className="pastel-option-pill pastel-pill-blush text-sm font-medium cursor-pointer"
        >
          Create account
        </button>
      </div>

      <form
        onSubmit={handleSubmit}
        noValidate
        className="pastel-composer-card space-y-5 rounded-[var(--radius-md)] border border-[var(--border-hairline)] p-6 shadow-[var(--shadow-ambient)] sm:p-7"
      >
        {submitError ? <ErrorState title="Could not sign in" message={submitError} /> : null}

        <div className="space-y-1.5">
          <Label htmlFor="auth-username">Username</Label>
          <Input
            ref={usernameRef}
            id="auth-username"
            name="username"
            type="text"
            autoComplete="username"
            value={username}
            onBlur={handleUsernameBlur}
            onChange={(e) => {
              const val = e.target.value;
              setUsername(val);
              if (fieldErrors.username) {
                setFieldErrors((prev) => ({ ...prev, username: "" }));
              }
            }}
            aria-invalid={Boolean(fieldErrors.username)}
            aria-describedby="auth-username-hint auth-username-error"
            placeholder="e.g. quiet_listener"
            required
          />
          <p id="auth-username-hint" className="text-sm text-[var(--text-secondary)]">
            3–50 characters. Any pseudonym works.
          </p>
          {fieldErrors.username ? (
            <p id="auth-username-error" className="text-sm text-[var(--status-error)]">
              {fieldErrors.username}
            </p>
          ) : (
            <span id="auth-username-error" className="sr-only" />
          )}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="auth-password">Password</Label>
          <div className="relative">
            <Input
              ref={passwordRef}
              id="auth-password"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete={mode === "register" ? "new-password" : "current-password"}
              value={password}
              onBlur={handlePasswordBlur}
              onChange={(e) => {
                const val = e.target.value;
                setPassword(val);
                if (fieldErrors.password) {
                  setFieldErrors((prev) => ({ ...prev, password: "" }));
                }
              }}
              aria-invalid={Boolean(fieldErrors.password)}
              aria-describedby="auth-password-hint auth-password-error"
              className="pr-12"
              placeholder="Minimum 8 characters"
              required
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-pressed={showPassword}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute right-1.5 top-1/2 inline-flex h-9 w-9 -translate-y-1/2 items-center justify-center text-[var(--text-secondary)] hover:text-[var(--foreground)]"
            >
              {showPassword ? (
                <EyeOff className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Eye className="h-4 w-4" aria-hidden="true" />
              )}
              <span className="visually-hidden">
                Note: Showing password reveals characters visually on screen.
              </span>
            </button>
          </div>
          <p id="auth-password-hint" className="text-sm text-[var(--text-secondary)]">
            At least 8 characters.
          </p>
          {fieldErrors.password ? (
            <p id="auth-password-error" className="text-sm text-[var(--status-error)]">
              {fieldErrors.password}
            </p>
          ) : (
            <span id="auth-password-error" className="sr-only" />
          )}
        </div>

        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? "Signing in..." : mode === "login" ? "Sign in" : "Create account"}
        </Button>
      </form>

      <div className="flex items-start gap-2.5 border-t border-[var(--border-hairline)] pt-5 text-sm leading-relaxed text-[var(--text-secondary)]">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--sage)]" aria-hidden="true" />
        <p>
          Memory Vault notes use an extra device-only password you choose separately inside the Vault.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-[var(--text-secondary)]">
        <span className="inline-flex items-center gap-1.5">
          <Lock className="h-3.5 w-3.5" aria-hidden="true" />
          Tab session only
        </span>
        <div className="flex items-center gap-4">
          <Link href="/blank" className="hover:text-[var(--foreground)] hover:underline">
            Try Blank Mode
          </Link>
          <button
            type="button"
            onClick={() => setHelpOpen(true)}
            className="text-[var(--warm-clay)] hover:underline cursor-pointer"
          >
            Need Help Now?
          </button>
        </div>
      </div>
    </div>
  );
}
