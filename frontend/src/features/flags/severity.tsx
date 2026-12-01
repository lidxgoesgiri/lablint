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

/** Translucent fill behind flagged content. */
export const SEVERITY_TINT: Record<Severity, string> = {
  error: "bg-sev-error/12",
  warning: "bg-sev-warning/12",
  info: "bg-sev-info/12",
};

export const SEVERITY_BORDER: Record<Severity, string> = {
  error: "border-sev-error/60",
  warning: "border-sev-warning/60",
  info: "border-sev-info/60",
};

export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const Icon = SEVERITY_ICON[severity];
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1 rounded-full px-2 text-xs font-medium",
        SEVERITY_TINT[severity],
        SEVERITY_TEXT[severity],
        className,
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {SEVERITY_LABEL[severity]}
    </span>
  );
}
