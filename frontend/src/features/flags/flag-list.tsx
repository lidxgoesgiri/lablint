"use client";

import { AnimatePresence, motion } from "motion/react";
import { Check, ChevronDown, CircleAlert, Copy, FileSearch, MessageSquareText } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { ClaimGraph, Flag, Severity } from "@/lib/api/types";
import { duration, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import {
  CHECKS,
  FINGERPRINTS,
  SEVERITIES,
  SEVERITY_LABEL,
  comparedWith,
  countBySeverity,
  formatMeasured,
  formatTrace,
  namedMistakes,
  traceToText,
} from "./format";
import { FlagVisual } from "./flag-visual";
import { SEVERITY_ICON, SEVERITY_TEXT, SeverityBadge } from "./severity";

type Props = {
  flags: Flag[];
  /** The claims behind the flags, for the charts that plot the report's own data. */
  graph?: ClaimGraph;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onShowInReport: (flag: Flag) => void;
};

/** Flag list with severity filter, inline actions and the detail panel (FR-RS-2). */
export function FlagList({ flags, graph, selectedId, onSelect, onShowInReport }: Props) {
  const counts = countBySeverity(flags);
  const [hidden, setHidden] = useState<Set<Severity>>(new Set());
  const visible = flags.filter((f) => !hidden.has(f.severity));

  const toggle = (s: Severity) =>
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(s)) next.delete(s);
      else next.add(s);
      return next;
    });

  return (
    <div className="space-y-3">
      {/* The summary is the filter: each tile shows a count and toggles that severity. */}
      <div role="group" aria-label="Filter by severity" className="grid grid-cols-3 gap-1.5">
        {SEVERITIES.map((s) => {
          const on = !hidden.has(s);
          const Icon = SEVERITY_ICON[s];
          return (
            <button
              key={s}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(s)}
              className={cn(
                "hover-wash press rounded-2xl border px-3.5 py-3 text-left",
                on ? "border-border bg-surface shadow-(--shadow-surface)" : "border-dashed border-border-strong opacity-80",
              )}
            >
              <span className="tabular block text-2xl leading-none">{counts[s]}</span>
              <span className={cn("mt-2 flex items-center gap-1 text-xs font-medium", SEVERITY_TEXT[s], !on && "line-through")}>
                <Icon aria-hidden className="size-3.5" />
                {SEVERITY_LABEL[s]}
              </span>
            </button>
          );
        })}
      </div>
      <ul className="relative space-y-2" aria-label="Flags">
        <AnimatePresence initial={true} mode="popLayout">
          {visible.map((flag, i) => {
            const selected = flag.id === selectedId;
            return (
              // The card resizes with a FLIP transform when its detail opens, so nothing animates height.
              <motion.li
                key={flag.id}
                layout
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0, transition: { ...spring.snappy, delay: i * stagger.tight } }}
                exit={{ opacity: 0, x: -16, transition: { duration: duration.fast } }}
                transition={spring.fluid}
                style={{ borderRadius: 20 }}
                className={cn("relative overflow-hidden", selected ? "surface-raised" : "surface")}
              >
                <FlagCard
                  flag={flag}
                  graph={graph}
                  selected={selected}
                  onSelect={() => onSelect(flag.id)}
                  onShowInReport={() => onShowInReport(flag)}
                />
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>
      {visible.length === 0 && <p className="text-sm text-muted-foreground">No flags match the filter</p>}
    </div>
  );
}

/** Toggle chip. "Off" is shown with a dashed outline and a strike, not with color alone. */
export function FilterPill({
  pressed,
  onClick,
  children,
}: {
  pressed: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className={cn(
        "hover-wash press inline-flex h-8 items-center gap-2 rounded-full border px-3 text-[0.8125rem]",
        pressed ? "border-border-strong bg-surface-raised" : "border-dashed border-border-strong line-through opacity-80",
      )}
    >
      {children}
    </button>
  );
}

function FlagCard({
  flag,
  graph,
  selected,
  onSelect,
  onShowInReport,
}: {
  flag: Flag;
  graph?: ClaimGraph;
  selected: boolean;
  onSelect: () => void;
  onShowInReport: () => void;
}) {
  const explanationRef = useRef<HTMLParagraphElement>(null);
  const explainPending = useRef(false);
  const [mistake] = namedMistakes(flag);
  const against = comparedWith(flag);

  useEffect(() => {
    if (selected && explainPending.current) {
      explainPending.current = false;
      explanationRef.current?.focus();
    }
  }, [selected]);

  return (
    <article aria-labelledby={`flag-${flag.id}-title`} className="group relative p-1">
      <motion.div layout="position" transition={spring.fluid}>
        <button
          type="button"
          aria-expanded={selected}
          aria-controls={`flag-${flag.id}-detail`}
          onClick={onSelect}
          className="hover-wash block w-full space-y-3 rounded-xl p-3 text-left"
        >
          <span className="flex items-start gap-2">
            <SeverityBadge severity={flag.severity} className="shrink-0" />
            <span id={`flag-${flag.id}-title`} className="min-w-0 flex-1 pt-px text-[0.9375rem] leading-snug font-medium">
              <span className="tabular text-[0.9em]">{flag.check}</span> {CHECKS[flag.check] ?? ""}
              {flag.quantity && <span className="font-normal text-muted-foreground"> · {flag.quantity}</span>}
            </span>
            <ChevronDown
              aria-hidden
              className={cn("mt-0.5 size-4 shrink-0 text-faint transition-transform duration-(--dur-fast)", selected && "rotate-180")}
            />
          </span>
          {(flag.reported || against) && (
            <span className="grid grid-cols-2 gap-3">
              <Value label="Reported" value={formatMeasured(flag.reported)} />
              <Value label={against?.label ?? "Expected"} value={formatMeasured(against?.value ?? null)} />
            </span>
          )}
          {/* Open, the detail names it with its confidence and the other candidates. */}
          {mistake && !selected && (
            <span className="block text-sm text-sev-warning">
              {mistake.confidence === "likely" ? "" : "Possibly: "}
              {FINGERPRINTS[mistake.code]}
            </span>
          )}
        </button>
        <ActionBar
          flag={flag}
          onExplain={() => {
            if (selected) return explanationRef.current?.focus();
            explainPending.current = true;
            onSelect();
          }}
          onShowInReport={onShowInReport}
        />
      </motion.div>
      <AnimatePresence initial={false} mode="popLayout">
        {selected && (
          <motion.div
            key="detail"
            layout="position"
            id={`flag-${flag.id}-detail`}
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, transition: { duration: duration.instant } }}
            transition={spring.fluid}
          >
            <FlagDetail flag={flag} graph={graph} explanationRef={explanationRef} />
          </motion.div>
        )}
      </AnimatePresence>
    </article>
  );
}

function Value({ label, value }: { label: string; value: string }) {
  return (
    <span className="block">
      <span className="block text-xs text-faint">{label}</span>
      <span translate="no" className="tabular text-[0.9375rem]">
        {value}
      </span>
    </span>
  );
}

/** Copy trace, Explain, Show in report. Always reachable, brighter on hover or focus; no Auto-Fix. */
function ActionBar({ flag, onExplain, onShowInReport }: { flag: Flag; onExplain: () => void; onShowInReport: () => void }) {
  const [result, setResult] = useState<"copied" | "failed" | null>(null);
  useEffect(() => {
    if (!result) return;
    const t = setTimeout(() => setResult(null), result === "copied" ? 1500 : 2000);
    return () => clearTimeout(t);
  }, [result]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(traceToText(flag));
      setResult("copied");
    } catch {
      // The browser may refuse: no permission, a page without focus, or no clipboard at all over plain http.
      setResult("failed");
    }
  };

  return (
    <div
      role="toolbar"
      aria-label={`Actions for ${flag.check}`}
      className="flex flex-wrap gap-0.5 px-1 pb-1 opacity-80 transition-opacity duration-(--dur-instant) group-focus-within:opacity-100 group-hover:opacity-100"
    >
      <ActionButton onClick={copy} label={result === "copied" ? "Copied" : result === "failed" ? "Copy failed" : "Copy trace"}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.span
            key={result ?? "copy"}
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.6, opacity: 0 }}
            transition={spring.snappy}
          >
            {result === "copied" ? (
              <Check aria-hidden className="size-3.5 text-ok" />
            ) : result === "failed" ? (
              <CircleAlert aria-hidden className="size-3.5 text-sev-error" />
            ) : (
              <Copy aria-hidden className="size-3.5" />
            )}
          </motion.span>
        </AnimatePresence>
      </ActionButton>
      <ActionButton onClick={onExplain} label="Explain">
        <MessageSquareText aria-hidden className="size-3.5" />
      </ActionButton>
      <ActionButton onClick={onShowInReport} label="Show in report">
        <FileSearch aria-hidden className="size-3.5" />
      </ActionButton>
      <span className="sr-only" aria-live="polite">
        {result === "copied" ? "Trace copied to clipboard" : result === "failed" ? "Copy failed" : ""}
      </span>
    </div>
  );
}

function ActionButton({ onClick, label, children }: { onClick: () => void; label: string; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="hover-wash press inline-flex h-8 items-center gap-1.5 rounded-full px-2.5 text-[0.8125rem] text-muted-foreground hover:text-foreground"
    >
      {children}
      {label}
    </button>
  );
}

export function FlagDetail({
  flag,
  graph,
  explanationRef,
}: {
  flag: Flag;
  graph?: ClaimGraph;
  explanationRef?: React.Ref<HTMLParagraphElement>;
}) {
  const mistakes = namedMistakes(flag);
  return (
    <div className="space-y-5 px-3 pt-2 pb-3 text-sm">
      <section aria-label="Explanation">
        <p className="mb-1.5 text-xs font-medium text-faint">Explanation</p>
        <p
          ref={explanationRef}
          tabIndex={-1}
          id={`flag-${flag.id}-explanation`}
          className="rounded-sm text-[0.9375rem] leading-relaxed outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-4 focus-visible:ring-offset-surface-raised"
        >
          {flag.explanation}
        </p>
      </section>
      <FlagVisual flag={flag} graph={graph} />
      {/* Null where the engine looks for no mistake behind the number, as for a conclusion. */}
      {(flag.fingerprint || mistakes.length > 0) && (
        <section aria-label="Error fingerprint">
          <p className="mb-1.5 text-xs font-medium text-faint">Error fingerprint</p>
          {mistakes.length ? (
            <ul className="space-y-1.5">
              {mistakes.map((f) => (
                <li key={f.code} className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                  <span className="tabular rounded-md border border-sev-warning/40 px-1.5 py-0.5 text-xs text-sev-warning">{f.code}</span>
                  <span>{FINGERPRINTS[f.code]}</span>
                  <span className="text-xs text-muted-foreground">
                    {f.confidence}
                    {f.reproduced != null && (
                      <>
                        , reproduces <span className="tabular">{f.reproduced}</span>
                      </>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">No known mistake reproduces this number.</p>
          )}
        </section>
      )}
      <section aria-label="Calculation trace">
        <p className="mb-1.5 text-xs font-medium text-faint">Calculation trace</p>
        <ol translate="no" className="well space-y-1.5 rounded-xl p-3 text-xs leading-relaxed">
          {formatTrace(flag).map(({ name, detail }, i) => (
            <li key={i} className="grid grid-cols-[1.5rem_1fr] gap-1">
              <span className="tabular text-faint">{i + 1}.</span>
              <span>
                <span className={cn("font-medium", name === "fingerprint" && "text-sev-warning")}>{name}</span>
                {detail && <span className="tabular break-words text-muted-foreground"> {detail}</span>}
              </span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
