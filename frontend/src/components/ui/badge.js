import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-[4px] px-2 py-0.5 text-[11px] font-medium tracking-[0.06em] uppercase",
  {
    variants: {
      variant: {
        default: "bg-[var(--lavender)]/12 text-[var(--badge-default-text)]",
        sage: "bg-[var(--sage)]/12 text-[var(--badge-sage-text)]",
        clay: "bg-[var(--warm-clay)]/14 text-[var(--badge-clay-text)]",
        muted: "bg-[var(--badge-muted-bg)] text-[var(--text-secondary)]",
      },
    },
    defaultVariants: {
      variant: "muted",
    },
  }
);

export function Badge({ className, variant, ...props }) {
  return <span className={cn(badgeVariants({ variant, className }))} {...props} />;
}
