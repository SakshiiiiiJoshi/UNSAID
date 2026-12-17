import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef(function Input({ className, type = "text", ...props }, ref) {
  return (
    <input
      type={type}
      ref={ref}
      className={cn(
        "flex min-h-[46px] w-full rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] px-4 py-2.5 text-base text-[var(--foreground)] placeholder:text-[var(--text-muted)] transition-colors focus-visible:border-[var(--lavender)]/60 disabled:cursor-not-allowed disabled:opacity-45",
        className
      )}
      {...props}
    />
  );
});

export function Label({ className, htmlFor, ...props }) {
  return (
    <label
      htmlFor={htmlFor}
      className={cn("inline-block text-xs font-medium tracking-wide text-[var(--text-secondary)]", className)}
      {...props}
    />
  );
}
