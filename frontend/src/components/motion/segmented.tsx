"use client";

import type { LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import { useRef } from "react";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

export type SegmentedOption<T extends string> = { value: T; label: string; icon?: LucideIcon };

type Props<T extends string> = {
  options: SegmentedOption<T>[];
  /** `null` means nothing is chosen yet. */
  value: T | null;
  onChange: (value: T) => void;
  label: string;
  /** "tabs" adds tab semantics and arrow keys; "buttons" are toggle buttons. */
  variant?: "tabs" | "buttons";
  /** For tabs: the id of the panel they control, and the id each tab gets. */
  panelId?: string;
  tabId?: (value: T) => string;
  className?: string;
};

/**
 * Segmented control whose selection is a clipped copy of the row in its active colors. Moving the
 * selection only animates `clip-path`, so the pill and the label color change together on the
 * compositor (docs/ui-ux.md 7.1). Segments share one width, which keeps the clip a plain percentage.
 */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  variant = "buttons",
  panelId,
  tabId,
  className,
}: Props<T>) {
  const reduced = useReducedMotion();
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const n = options.length;
  const index = options.findIndex((o) => o.value === value);
  const at = index < 0 ? 0 : index;
  const clip = `inset(0% ${((n - 1 - at) * 100) / n}% 0% ${(at * 100) / n}% round 999px)`;
  const tabs = variant === "tabs";

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (!tabs) return;
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = (at + step + n) % n;
    onChange(options[next].value);
    buttons.current[next]?.focus();
  };

  const row = "grid auto-cols-fr grid-flow-col";
  const cell =
    "flex min-h-9 items-center justify-center gap-1.5 px-2 py-1.5 text-center text-xs leading-tight font-medium sm:px-4 sm:text-[0.8125rem]";

  return (
    <div
      role={tabs ? "tablist" : "group"}
      aria-label={label}
      onKeyDown={onKeyDown}
      className={cn("well relative inline-block rounded-full p-1", className)}
    >
      <div className={row}>
        {options.map((o, i) => {
          const active = o.value === value;
          return (
            <button
              key={o.value}
              ref={(el) => {
                buttons.current[i] = el;
              }}
              type="button"
              role={tabs ? "tab" : undefined}
              id={tabs ? tabId?.(o.value) : undefined}
              aria-selected={tabs ? active : undefined}
              aria-controls={tabs ? panelId : undefined}
              aria-pressed={tabs ? undefined : active}
              tabIndex={tabs && !active && index >= 0 ? -1 : 0}
              onClick={() => onChange(o.value)}
              className={cn(cell, "hover-wash press rounded-full text-muted-foreground")}
            >
              {o.icon && <o.icon aria-hidden className="hidden size-3.5 shrink-0 sm:block" />}
              {o.label}
            </button>
          );
        })}
      </div>
      <motion.div
        aria-hidden
        initial={false}
        animate={{ clipPath: clip, opacity: index < 0 ? 0 : 1 }}
        transition={reduced ? { duration: 0 } : spring.snappy}
        className={cn(row, "pointer-events-none absolute inset-1 bg-primary text-primary-foreground")}
      >
        {options.map((o) => (
          <span key={o.value} className={cell}>
            {o.icon && <o.icon className="hidden size-3.5 shrink-0 sm:block" />}
            {o.label}
          </span>
        ))}
      </motion.div>
    </div>
  );
}
