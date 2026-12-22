"use client";

import { AnimatePresence, motion } from "motion/react";
import { ArrowDown, LoaderCircle, TriangleAlert, XCircle } from "lucide-react";
import { duration, ease, spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

export type PillState =
  | { kind: "busy"; label: string }
  | { kind: "review"; label: string }
  | { kind: "issues"; label: string }
  | { kind: "ok"; label: string }
  | { kind: "failed"; label: string }
  | { kind: "idle"; label: string };

/**
 * Dynamic status pill (docs/ui-ux.md 5): width and content morph with `layout`,
 * amber pulse when issues were found, a check that wipes in when every number checks out.
 * `href` makes it lead to what it counts: on a phone that sits below the whole report.
 */
export function StatusPill({ state, href, className }: { state: PillState; href?: string; className?: string }) {
  return (
    <motion.div
      layout
      transition={spring.snappy}
      role="status"
      aria-live="polite"
      // The radius lives in `style` so Motion can keep it round while the pill resizes.
      style={{ borderRadius: 999 }}
      className={cn("surface inline-flex h-8 shrink-0 items-center gap-2 overflow-hidden px-3 text-[0.8125rem] font-medium", className)}
    >
      <Icon state={state} />
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span
          key={state.label}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={spring.snappy}
          className="whitespace-nowrap"
        >
          {href ? (
            <a href={href} className="inline-flex items-center gap-1.5 rounded-sm underline-offset-4 hover:underline">
              {state.label}
              <ArrowDown aria-hidden className="size-3.5 text-muted-foreground lg:hidden" />
            </a>
          ) : (
            state.label
          )}
        </motion.span>
      </AnimatePresence>
    </motion.div>
  );
}

function Icon({ state }: { state: PillState }) {
  switch (state.kind) {
    case "busy":
      return <LoaderCircle aria-hidden className="size-4 animate-spin text-muted-foreground motion-reduce:animate-none" />;
    case "review":
      return <span aria-hidden className="size-2 rounded-full bg-primary" />;
    case "issues":
      return (
        <span aria-hidden className="relative flex size-4 items-center justify-center text-sev-warning">
          {/* Three pulses to draw the eye, then it rests. */}
          <span className="absolute inline-flex size-3 animate-ping rounded-full bg-sev-warning/40 [animation-fill-mode:forwards] [animation-iteration-count:3] motion-reduce:hidden" />
          <TriangleAlert className="relative size-4" />
        </span>
      );
    case "ok":
      return (
        <motion.svg
          aria-hidden
          viewBox="0 0 16 16"
          className="size-4 text-ok"
          initial={{ clipPath: "inset(0% 100% 0% 0%)" }}
          animate={{ clipPath: "inset(0% 0% 0% 0%)" }}
          transition={{ duration: duration.normal, ease: ease.editorial }}
        >
          <path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
        </motion.svg>
      );
    case "failed":
      return <XCircle aria-hidden className="size-4 text-sev-error" />;
    default:
      return <span aria-hidden className="size-2 rounded-full bg-faint" />;
  }
}

export function issuesLabel(count: number): string {
  if (count === 0) return "No mistakes found";
  return `${count} ${count === 1 ? "issue" : "issues"} found`;
}
