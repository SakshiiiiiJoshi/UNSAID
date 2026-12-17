"use client";

import * as React from "react";
import * as SwitchPrimitives from "@radix-ui/react-switch";
import { cn } from "@/lib/utils";

export const Switch = React.forwardRef(function Switch({ className, ...props }, ref) {
  return (
    <SwitchPrimitives.Root
      ref={ref}
      className={cn(
        "peer inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border border-[var(--border-subtle)] bg-[var(--surface-elevated)] transition-colors data-[state=checked]:bg-[var(--lavender)] disabled:cursor-not-allowed disabled:opacity-45",
        className
      )}
      {...props}
    >
      <SwitchPrimitives.Thumb
        className="pointer-events-none block h-4 w-4 translate-x-1 rounded-full bg-[var(--foreground)] transition-transform data-[state=checked]:translate-x-6 data-[state=checked]:bg-[var(--plum-ink)]"
      />
    </SwitchPrimitives.Root>
  );
});
