"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Archive,
  Feather,
  Home,
  Lock,
  Settings,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { HelpNowDialog } from "@/components/help-now-dialog";

const DESKTOP_NAV = [
  { href: "/", label: "room" },
  { href: "/blank", label: "blank mode" },
  { href: "/gym", label: "conversation gym" },
  { href: "/check-in", label: "emotional check-in" },
  { href: "/vault", label: "memory vault" },
];

const MOBILE_NAV = [
  { href: "/", label: "room", icon: Home },
  { href: "/blank", label: "blank", icon: Feather },
  { href: "/check-in", label: "check-in", icon: Activity },
  { href: "/vault", label: "vault", icon: Archive },
  { href: "/settings", label: "settings", icon: Settings },
];

export function AppShell({ children }) {
  const pathname = usePathname();
  const {
    isAuthenticated,
    user,
    selectedProvider,
    setSelectedProvider,
    colorTheme,
    toggleColorTheme,
    helpOpen,
    setHelpOpen,
  } = useAuth();

  return (
    <div className="sanctuary-backdrop min-h-screen flex flex-col">
      <a
        href="#main-content"
        className="visually-hidden focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-[var(--lavender)] focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-[var(--plum-ink)]"
      >
        Skip to main content
      </a>

      <header className="relative z-40 border-b border-[var(--border-hairline)] bg-[var(--header-bg)] backdrop-blur-md">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 px-5 py-4 sm:px-10">
          <Link
            href="/"
            className="font-editorial text-2xl italic tracking-tight text-[var(--foreground)] sm:text-[26px]"
          >
            unsaid.
          </Link>

          {isAuthenticated ? (
            <nav aria-label="Primary navigation" className="hidden items-center gap-5 xl:gap-7 lg:flex">
              {DESKTOP_NAV.map((item) => {
                const active = item.href.includes("#") ? false : pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={`relative py-1.5 text-[13px] xl:text-sm tracking-[0.02em] transition-colors whitespace-nowrap ${
                      active
                        ? "text-[var(--foreground)]"
                        : "text-[var(--text-soft)] hover:text-[var(--foreground)]"
                    }`}
                  >
                    <span>{item.label}</span>
                    {active ? (
                      <span
                        aria-hidden="true"
                        className="absolute bottom-0 left-1/2 h-1 w-1 -translate-x-1/2 rounded-full bg-[var(--lavender)]"
                      />
                    ) : null}
                  </Link>
                );
              })}
            </nav>
          ) : null}

          <div className="flex items-center gap-3 sm:gap-3.5">
            {isAuthenticated ? (
              <Link
                href="/settings"
                aria-label="Settings"
                className={`hidden items-center gap-1.5 text-sm transition-colors sm:inline-flex ${
                  pathname === "/settings"
                    ? "text-[var(--foreground)]"
                    : "text-[var(--text-soft)] hover:text-[var(--foreground)]"
                }`}
              >
                <Settings className="h-4 w-4" aria-hidden="true" />
                <span>settings</span>
              </Link>
            ) : null}

            <button
              type="button"
              onClick={toggleColorTheme}
              aria-pressed={colorTheme === "pastel"}
              aria-label={
                colorTheme === "pastel"
                  ? "Switch to Obsidian dark theme"
                  : "Switch to Pastel card theme to lighten the mood"
              }
              title={
                colorTheme === "pastel"
                  ? "Obsidian dark theme"
                  : "Pastel mood theme"
              }
              className={`inline-flex min-h-[38px] items-center rounded-[var(--radius-sm)] border px-3.5 py-1.5 text-sm font-medium transition-colors cursor-pointer ${
                colorTheme === "pastel"
                  ? "border-transparent bg-[#F8C1CF] text-[#1A1424] hover:bg-[#FAD2DC]"
                  : "border-[var(--border-subtle)] bg-[var(--surface)]/80 text-[var(--text-soft)] hover:border-[var(--border-strong)] hover:text-[var(--foreground)]"
              }`}
            >
              <span>Pastel</span>
            </button>

            {isAuthenticated ? (
              <div className="hidden items-center gap-1.5 rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface)]/80 px-2.5 py-1 text-sm text-[var(--text-soft)] sm:inline-flex">
                <Lock className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
                <label htmlFor="nav-provider-select" className="sr-only">
                  AI model provider
                </label>
                <select
                  id="nav-provider-select"
                  value={selectedProvider}
                  onChange={(e) => setSelectedProvider(e.target.value)}
                  className="bg-transparent text-sm text-[var(--foreground)] focus:outline-none cursor-pointer"
                >
                  <option value="ollama" className="bg-[var(--surface)] text-[var(--foreground)]">local · ollama</option>
                  <option value="gemini" className="bg-[var(--surface)] text-[var(--foreground)]">cloud · gemini</option>
                  <option value="groq" className="bg-[var(--surface)] text-[var(--foreground)]">cloud · groq</option>
                  <option value="nvidia" className="bg-[var(--surface)] text-[var(--foreground)]">cloud · nvidia</option>
                </select>
              </div>
            ) : null}

            {isAuthenticated ? (
              <Link
                href="/settings"
                className="hidden text-sm text-[var(--sage)] hover:underline sm:inline"
              >
                {user?.username}
              </Link>
            ) : pathname !== "/" && pathname !== "/auth" ? (
              <Link
                href="/"
                className="text-sm font-medium text-[var(--text-soft)] hover:text-[var(--foreground)]"
              >
                sign in
              </Link>
            ) : null}

            <button
              type="button"
              onClick={() => setHelpOpen(true)}
              className="min-h-[38px] rounded-[var(--radius-sm)] border border-[var(--status-urgent-border)] bg-[var(--status-urgent-bg)] px-4 text-sm font-medium text-[var(--button-clay-text)] transition-colors hover:bg-[var(--button-clay-hover)] whitespace-nowrap"
            >
              Help Now
            </button>
          </div>
        </div>
      </header>

      <main
        id="main-content"
        className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 px-5 pb-24 pt-4 sm:px-10 lg:pb-14"
      >
        {children}
      </main>

      <footer className="relative z-10 hidden border-t border-[var(--border-hairline)] py-5 text-sm text-[var(--text-secondary)] lg:block">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-4 px-10">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-editorial text-base italic text-[var(--foreground)]">unsaid.</span>
            <span aria-hidden="true">·</span>
            <Link href="/onboarding" className="hover:text-[var(--foreground)]">
              privacy overview
            </Link>
            <span aria-hidden="true">·</span>
            <span>client AES-GCM vault · no browser chat storage</span>
          </div>

          <button
            type="button"
            onClick={() => setHelpOpen(true)}
            className="text-sm text-[var(--warm-clay)] hover:underline"
          >
            Need immediate support? Help Now →
          </button>
        </div>
      </footer>

      {isAuthenticated ? (
        <nav
          aria-label="Mobile navigation"
          className="fixed bottom-0 left-0 right-0 z-40 border-t border-[var(--border-hairline)] bg-[var(--header-bg)] backdrop-blur-md lg:hidden"
        >
          <div className="mx-auto flex max-w-lg items-center justify-around px-2 py-1.5">
            {MOBILE_NAV.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex min-h-[44px] min-w-[54px] flex-col items-center justify-center gap-0.5 px-2 py-1 text-xs ${
                    active ? "text-[var(--lavender)]" : "text-[var(--text-secondary)]"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>
      ) : null}

      <HelpNowDialog open={helpOpen} onOpenChange={setHelpOpen} />
    </div>
  );
}
