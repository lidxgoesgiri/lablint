"use client";

import { AnimatePresence, motion } from "motion/react";
import { Check, Copy, FileSearch, MessageSquareText } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Flag, Severity } from "@/lib/api/types";
import { duration, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { CHECKS, FINGERPRINTS, SEVERITIES, countBySeverity, formatMeasured, formatStep, traceToText } from "./format";
import { SEVERITY_TEXT, SeverityBadge } from "./severity";

type Props = {
  flags: Flag[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onShowInReport: (flag: Flag) => void;
};

/** Flag list with severity filter, inline actions and the detail panel (FR-RS-2). */
export function FlagList({ flags, selectedId, onSelect, onShowInReport }: Props) {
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
      <div role="group" aria-label="Filter by severity" className="flex flex-wrap gap-2">
        {SEVERITIES.map((s) => (
          <FilterPill key={s} pressed={!hidden.has(s)} onClick={() => toggle(s)}>
            <SeverityBadge severity={s} className="border-0 px-0 py-0" />
            <span className="tabular">{counts[s]}</span>
          </FilterPill>
        ))}
      </div>
      <motion.ul className="space-y-2" aria-label="Flags">
        <AnimatePresence initial={true} mode="popLayout">
          {visible.map((flag, i) => (
            <motion.li
              key={flag.id}
              layout
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0, transition: { ...spring.snappy, delay: i * stagger.tight } }}
              exit={{ opacity: 0, x: -16, transition: { duration: duration.fast } }}
            >
              <FlagCard
                flag={flag}
                selected={flag.id === selectedId}
                onSelect={() => onSelect(flag.id)}
                onShowInReport={() => onShowInReport(flag)}
              />
            </motion.li>
          ))}
        </AnimatePresence>
      </motion.ul>
      {visible.length === 0 && <p className="text-sm text-muted-foreground">No flags match the filter.</p>}
    </div>
  );
}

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
        "inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs transition-[opacity,background-color] duration-(--dur-instant)",
        pressed ? "border-border bg-accent" : "border-dashed border-border opacity-60 line-through",
      )}
    >
      {children}
    </button>
  );
}

function FlagCard({
  flag,
  selected,
  onSelect,
  onShowInReport,
}: {
  flag: Flag;
  selected: boolean;
  onSelect: () => void;
  onShowInReport: () => void;
}) {
  const explanationRef = useRef<HTMLParagraphElement>(null);
  const explainPending = useRef(false);

  useEffect(() => {
    if (selected && explainPending.current) {
      explainPending.current = false;
      explanationRef.current?.focus();
    }
  }, [selected]);

  return (
    <article
      aria-labelledby={`flag-${flag.id}-title`}
      className={cn(
        "group relative rounded-lg border bg-card transition-colors duration-(--dur-instant)",
        selected ? "border-ring/60" : "border-border hover:border-white/15",
      )}
    >
      <button
        type="button"
        aria-expanded={selected}
        aria-controls={`flag-${flag.id}-detail`}
        onClick={onSelect}
        className="w-full space-y-2 p-3 text-left"
      >
        <span className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={flag.severity} />
          <span id={`flag-${flag.id}-title`} className="text-sm font-medium">
            <span className="tabular">{flag.check}</span> {CHECKS[flag.check] ?? ""}
            {flag.quantity && <span className="text-muted-foreground"> · {flag.quantity}</span>}
          </span>
        </span>
        {(flag.reported || flag.expected) && (
          <span className="grid grid-cols-2 gap-2 text-xs">
            <Value label="Reported" value={formatMeasured(flag.reported)} />
            <Value label="Expected" value={formatMeasured(flag.expected)} />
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
      <AnimatePresence initial={false}>
        {selected && (
          <motion.div
            id={`flag-${flag.id}-detail`}
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={spring.fluid}
            className="overflow-hidden"
          >
            <FlagDetail flag={flag} explanationRef={explanationRef} />
          </motion.div>
        )}
      </AnimatePresence>
    </article>
  );
}

function Value({ label, value }: { label: string; value: string }) {
  return (
    <span className="block">
      <span className="block text-muted-foreground">{label}</span>
      <span className="tabular text-sm">{value}</span>
    </span>
  );
}

/** Copy trace, Explain, Show in report. Visible on hover or keyboard focus; no Auto-Fix. */
function ActionBar({ flag, onExplain, onShowInReport }: { flag: Flag; onExplain: () => void; onShowInReport: () => void }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const t = setTimeout(() => setCopied(false), 1500);
    return () => clearTimeout(t);
  }, [copied]);

  const copy = async () => {
    await navigator.clipboard.writeText(traceToText(flag));
    setCopied(true);
  };

  return (
    <div
      role="toolbar"
      aria-label={`Actions for ${flag.check}`}
      className="flex gap-1 px-3 pb-2 opacity-70 transition-opacity duration-(--dur-instant) group-hover:opacity-100 group-focus-within:opacity-100"
    >
      <ActionButton onClick={copy} label={copied ? "Copied" : "Copy trace"}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.span key={copied ? "ok" : "copy"} initial={{ scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.6, opacity: 0 }} transition={spring.snappy}>
            {copied ? <Check aria-hidden className="size-3.5 text-ok" /> : <Copy aria-hidden className="size-3.5" />}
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
        {copied ? "Trace copied to clipboard" : ""}
      </span>
    </div>
  );
}

function ActionButton({ onClick, label, children }: { onClick: () => void; label: string; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
    >
      {children}
      {label}
    </button>
  );
}

export function FlagDetail({
  flag,
  explanationRef,
}: {
  flag: Flag;
  explanationRef?: React.Ref<HTMLParagraphElement>;
}) {
  const fp = flag.fingerprint;
  return (
    <div className="space-y-4 border-t border-border p-3 text-sm">
      <section aria-label="Explanation">
        <h4 className="mb-1 text-xs text-muted-foreground">Explanation</h4>
        <p ref={explanationRef} tabIndex={-1} id={`flag-${flag.id}-explanation`} className="outline-none focus-visible:ring-2 focus-visible:ring-ring">
          {flag.explanation}
        </p>
      </section>
      <section aria-label="Error fingerprint">
        <h4 className="mb-1 text-xs text-muted-foreground">Error fingerprint</h4>
        {fp ? (
          <ul className="space-y-1">
            {[fp, ...flag.alternatives].map((f) => (
              <li key={f.code} className="flex flex-wrap items-baseline gap-2">
                <span className="tabular rounded border border-border px-1.5 py-0.5 text-xs">{f.code}</span>
                <span>{FINGERPRINTS[f.code] ?? "Unknown"}</span>
                <span className="text-xs text-muted-foreground">
                  {f.confidence}
                  {f.reproduced != null && <> · reproduces <span className="tabular">{f.reproduced}</span></>}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">No known mistake reproduces this number.</p>
        )}
      </section>
      <section aria-label="Calculation trace">
        <h4 className="mb-1 text-xs text-muted-foreground">Calculation trace</h4>
        <ol className="space-y-1 rounded-md border border-border bg-background/60 p-2 text-xs">
          {flag.trace.map((step, i) => {
            const { name, detail } = formatStep(step);
            return (
              <li key={i} className="grid grid-cols-[1.5rem_1fr] gap-1">
                <span className="tabular text-muted-foreground">{i + 1}.</span>
                <span>
                  <span className={cn("font-medium", step.step === "fingerprint" && SEVERITY_TEXT.warning)}>{name}</span>
                  {detail && <span className="tabular break-words text-muted-foreground"> {detail}</span>}
                </span>
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}
