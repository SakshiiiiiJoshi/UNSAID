"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { HelpNowPanel } from "@/components/help-now-dialog";

export default function HelpNowPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6 py-6">
      <Link
        href="/"
        className="inline-flex min-h-[44px] items-center gap-2 text-sm text-[var(--foreground)] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Quiet Room
      </Link>

      <div className="rounded-[var(--radius-md)] border border-[var(--status-urgent-border)] bg-[var(--help-bg)] p-6 sm:p-10">
        <HelpNowPanel />
      </div>
    </div>
  );
}
