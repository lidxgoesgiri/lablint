"use client";

import { AnimatePresence, motion } from "motion/react";
import { Maximize2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { FilterPill, FlagDetail } from "@/features/flags/flag-list";
import { CHECKS, SEVERITIES, formatMeasured } from "@/features/flags/format";
import { SeverityBadge } from "@/features/flags/severity";
import type { Severity } from "@/lib/api/types";
import { duration, ease, spring, stagger } from "@/lib/motion-tokens";
import { SpotlightCard } from "@/components/motion/spotlight-card";
import { allFlags, showcaseFlag } from "./data";
import { FingerprintCard } from "./fingerprint-card";

/** Section 4 (docs/ui-ux.md 4.4): bento cards 1, 2, 3 and 5. Card 4 waits for benchmark numbers. */
export function Bento() {
  return (
    <section id="features" aria-labelledby="features-title" className="py-24">
      <div className="mx-auto max-w-7xl px-4">
        <h2 id="features-title" className="text-3xl font-semibold tracking-tight sm:text-4xl">
          Every flag can be traced
        </h2>
        <p className="mt-3 max-w-2xl text-muted-foreground">
          Flags from the two synthetic example reports, exactly as the engine raised them.
        </p>
        <div className="mt-10 grid gap-4 md:grid-cols-6">
          <Card className="md:col-span-4" index={0}>
            <FilterCard />
          </Card>
          <Card className="md:col-span-2" index={1}>
            <TraceCard />
          </Card>
          <Card className="md:col-span-2" index={2}>
            <FingerprintCard />
          </Card>
          <Card className="md:col-span-4" index={3}>
            <PipelineCard />
          </Card>
        </div>
      </div>
    </section>
  );
}

function Card({ className, index, children }: { className?: string; index: number; children: React.ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 24 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.25 }}
      transition={{ duration: duration.normal, ease: ease.editorial, delay: index * stagger.editorial }}
      className={className}
    >
      <SpotlightCard className="h-full p-5">{children}</SpotlightCard>
    </motion.div>
  );
}

const CHECK_CODES = [...new Set(allFlags.map((f) => f.check))];

/** Card 1: toggle severity and check code; the list filters with `layout`. */
function FilterCard() {
  const [severities, setSeverities] = useState<Set<Severity>>(new Set(SEVERITIES));
  const [checks, setChecks] = useState<Set<string>>(new Set(CHECK_CODES));
  const visible = allFlags.filter((f) => severities.has(f.severity) && checks.has(f.check));
  const flip = <T,>(set: Set<T>, v: T) => {
    const next = new Set(set);
    if (next.has(v)) next.delete(v);
    else next.add(v);
    return next;
  };

  return (
    <div>
      <h3 className="font-medium">Filter flags</h3>
      <p className="mt-1 text-sm text-muted-foreground">By severity and by check.</p>
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Severity">
        {SEVERITIES.map((s) => (
          <FilterPill key={s} pressed={severities.has(s)} onClick={() => setSeverities(flip(severities, s))}>
            <SeverityBadge severity={s} className="border-0 px-0 py-0" />
          </FilterPill>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Check">
        {CHECK_CODES.map((c) => (
          <FilterPill key={c} pressed={checks.has(c)} onClick={() => setChecks(flip(checks, c))}>
            <span className="tabular" title={CHECKS[c]}>
              {c}
            </span>
          </FilterPill>
        ))}
      </div>
      <ul className="mt-4 min-h-64 space-y-2" aria-live="polite">
        <AnimatePresence mode="popLayout" initial={false}>
          {visible.map((f) => (
            <motion.li
              key={f.id}
              layout
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, x: -16 }}
              transition={spring.snappy}
              className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-border bg-background/50 px-3 py-2 text-sm"
            >
              <SeverityBadge severity={f.severity} />
              <span className="tabular">{f.check}</span>
              <span className="text-muted-foreground">{CHECKS[f.check]}</span>
              {f.reported && f.expected && (
                <span className="tabular ml-auto text-xs text-muted-foreground">
                  {formatMeasured(f.reported)} → {formatMeasured(f.expected)}
                </span>
              )}
            </motion.li>
          ))}
        </AnimatePresence>
        {visible.length === 0 && <li className="text-sm text-muted-foreground">No flags match.</li>}
      </ul>
    </div>
  );
}

const NODES = ["Read", "Extract", "Validate", "Recompute", "Explain"];
const NODE_NOTE = ["ingestion", "AI model", "anchors", "engine", "templates"];

/** Card 2: the pipeline, with a beam lighting each node in turn. Paused when off screen. */
function PipelineCard() {
  const ref = useRef<HTMLDivElement>(null);
  const [paused, setPaused] = useState(true);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => setPaused(!entry.isIntersecting || document.hidden));
    const vis = () => setPaused(document.hidden);
    io.observe(el);
    document.addEventListener("visibilitychange", vis);
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", vis);
    };
  }, []);

  return (
    <div ref={ref} data-paused={paused}>
      <h3 className="font-medium">Pipeline</h3>
      <p className="mt-1 text-sm text-muted-foreground">Only the extract step uses AI. Every number on a flag comes from the engine.</p>
      <ol className="relative mt-6 grid grid-cols-2 gap-3 sm:grid-cols-5">
        <span aria-hidden className="absolute top-6 right-[10%] left-[10%] hidden h-px overflow-hidden bg-border sm:block">
          <span className="absolute inset-y-0 left-0 w-1/5 bg-gradient-to-r from-transparent via-primary to-transparent [animation:beam-move_5s_linear_infinite]" />
        </span>
        {NODES.map((n, i) => (
          <li
            key={n}
            className="relative z-10 rounded-xl border border-border bg-card px-3 py-3 text-center text-sm text-muted-foreground [animation:node-glow_5s_linear_infinite]"
            style={{ animationDelay: `${i}s` }}
          >
            <span className="block font-medium">{n}</span>
            <span className="block text-xs">{NODE_NOTE[i]}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** Card 5: one flag that opens into a dialog with its full calculation trace (`layoutId` morph). */
function TraceCard() {
  const [open, setOpen] = useState(false);
  const flag = showcaseFlag;
  const triggerRef = useRef<HTMLButtonElement>(null);

  return (
    <div>
      <h3 className="font-medium">Calculation trace</h3>
      <p className="mt-1 text-sm text-muted-foreground">Every step can be checked by hand, and copied.</p>
      <motion.button
        ref={triggerRef}
        type="button"
        layoutId="trace-card"
        transition={spring.fluid}
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        className="mt-4 w-full space-y-2 rounded-xl border border-border bg-background/50 p-3 text-left hover:border-white/15"
      >
        <span className="flex items-center justify-between gap-2">
          <SeverityBadge severity={flag.severity} />
          <Maximize2 aria-hidden className="size-4 text-muted-foreground" />
        </span>
        <span className="block text-sm">
          <span className="tabular">{flag.check}</span> {CHECKS[flag.check]} · {flag.quantity}
        </span>
        <span className="tabular block text-xs text-muted-foreground">
          {formatMeasured(flag.reported)} → {formatMeasured(flag.expected)}
        </span>
        <span className="block text-xs text-primary">Open the trace</span>
      </motion.button>
      <AnimatePresence>
        {open && (
          <TraceDialog
            onClose={() => {
              setOpen(false);
              triggerRef.current?.focus();
            }}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

function TraceDialog({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const flag = showcaseFlag;

  useEffect(() => {
    const el = ref.current;
    el?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key !== "Tab" || !el) return;
      // Focus trap, only while the dialog is open (docs/ui-ux.md 7.3).
      const items = el.querySelectorAll<HTMLElement>("button, [href], [tabindex]:not([tabindex='-1'])");
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
      <motion.div
        aria-hidden
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
      />
      <motion.div
        ref={ref}
        layoutId="trace-card"
        transition={spring.fluid}
        role="dialog"
        aria-modal="true"
        aria-labelledby="trace-dialog-title"
        data-lenis-prevent
        className="relative max-h-[85vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-border bg-popover"
      >
        <div className="flex items-center justify-between gap-2 border-b border-border p-4">
          <h3 id="trace-dialog-title" className="flex flex-wrap items-center gap-2 text-sm font-medium">
            <SeverityBadge severity={flag.severity} />
            <span className="tabular">{flag.check}</span> {CHECKS[flag.check]} · {flag.quantity}
          </h3>
          <button type="button" data-autofocus onClick={onClose} aria-label="Close" className="rounded-md p-1 hover:bg-accent">
            <X aria-hidden className="size-4" />
          </button>
        </div>
        <div className="grid grid-cols-2 gap-2 p-4 pb-0 text-sm">
          <div className="rounded-md border border-border px-2 py-1.5">
            <div className="text-xs text-muted-foreground">Reported</div>
            <div className="tabular">{formatMeasured(flag.reported)}</div>
          </div>
          <div className="rounded-md border border-border px-2 py-1.5">
            <div className="text-xs text-muted-foreground">Expected</div>
            <div className="tabular">{formatMeasured(flag.expected)}</div>
          </div>
        </div>
        <FlagDetail flag={flag} />
      </motion.div>
    </div>
  );
}
