import { Info, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Severity } from "@/lib/api/types";
import { SEVERITY_LABEL } from "./format";

export const SEVERITY_ICON: Record<Severity, LucideIcon> = {
  error: OctagonAlert,
  warning: TriangleAlert,
  info: Info,
};

/** Text color per severity. Never the only cue: always shown with icon and label (FR-RS-1). */
export const SEVERITY_TEXT: Record<Severity, string> = {
  error: "text-sev-error",
  warning: "text-sev-warning",
  info: "text-sev-info",
};

export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const Icon = SEVERITY_ICON[severity];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border border-current/30 px-2 py-0.5 text-xs font-medium",
        SEVERITY_TEXT[severity],
        className,
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {SEVERITY_LABEL[severity]}
    </span>
  );
}
