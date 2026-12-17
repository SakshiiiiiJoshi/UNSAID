import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[var(--radius-sm)] text-sm font-medium transition-colors duration-200 disabled:pointer-events-none disabled:opacity-45 min-h-[44px] px-5 py-2 cursor-pointer",
  {
    variants: {
      variant: {
        default: "bg-[var(--lavender)] text-[var(--plum-ink)] hover:bg-[var(--button-lavender-hover)]",
        secondary:
          "bg-[var(--surface-elevated)] text-[var(--foreground)] hover:bg-[var(--button-secondary-hover)]",
        outline:
          "border border-[var(--border-subtle)] bg-transparent text-[var(--foreground)] hover:border-[var(--border-strong)] hover:bg-[var(--surface)]",
        ghost:
          "bg-transparent text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--foreground)]",
        clay:
          "border border-[var(--status-urgent-border)] bg-[var(--status-urgent-bg)] text-[var(--button-clay-text)] hover:bg-[var(--button-clay-hover)]",
        sage: "bg-[var(--sage)] text-[var(--button-sage-ink)] hover:bg-[var(--button-sage-hover)]",
      },
      size: {
        default: "min-h-[44px] px-5 py-2",
        sm: "min-h-[38px] px-3.5 text-xs",
        lg: "min-h-[48px] px-6 text-base",
        icon: "h-10 w-10 p-0",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export const Button = React.forwardRef(function Button(
  { className, variant, size, asChild = false, ...props },
  ref
) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />;
});
