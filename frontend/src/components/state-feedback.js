"use client";

import { AlertCircle, Loader2, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

export function LoadingState({
  title = "Taking a quiet breath...",
  description = "Preparing your sanctuary space.",
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col items-center justify-center py-8 text-center"
    >
      <Loader2
        className="mb-3 h-4 w-4 animate-spin text-[var(--lavender)]"
        aria-hidden="true"
      />
      <p className="font-editorial text-xl text-[var(--foreground)]">{title}</p>
      <p className="mt-1 max-w-md text-sm text-[var(--text-secondary)]">{description}</p>
    </div>
  );
}

export function EmptyState({
  title = "Quiet here for now",
  description = "Nothing is saved automatically. Everything here remains optional.",
  actionLabel,
  onAction,
}) {
  return (
    <div className="border-t border-b border-[var(--border-hairline)] py-10 text-center">
      <p className="font-editorial text-2xl text-[var(--foreground)]">{title}</p>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-[var(--text-secondary)]">{description}</p>
      {actionLabel && onAction ? (
        <Button variant="secondary" size="sm" className="mt-5" onClick={onAction}>
          {actionLabel}
        </Button>
      ) : null}
    </div>
  );
}

export function ErrorState({
  title = "Something interrupted the connection",
  message = "Your words have not been lost from this view. You can try again whenever you're ready.",
  onRetry,
}) {
  return (
    <div
      role="alert"
      className="rounded-[var(--radius-sm)] border-l-2 border-[var(--status-error)] bg-[var(--status-error-bg)] px-5 py-4 text-left"
    >
      <div className="flex items-start gap-3">
        <AlertCircle
          className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-error)]"
          aria-hidden="true"
        />
        <div className="flex-1">
          <p className="text-sm font-medium text-[var(--foreground)]">{title}</p>
          <p className="mt-1 text-sm leading-relaxed text-[var(--text-secondary)]">{message}</p>
          {onRetry ? (
            <button
              type="button"
              onClick={onRetry}
              className="mt-2.5 inline-flex items-center gap-1.5 text-sm font-medium text-[var(--warm-clay)] hover:underline"
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              Try again
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
