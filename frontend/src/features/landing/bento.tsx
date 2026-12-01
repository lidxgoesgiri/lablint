"use client";

import { AnimatePresence, motion } from "motion/react";
import { ArrowUpRight, RotateCcw, X } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { AmbientToggle } from "@/components/motion/ambient-toggle";
import { ReadAlong } from "@/components/motion/read-along";
import { SpotlightCard } from "@/components/motion/spotlight-card";
import { FilterPill, FlagDetail } from "@/features/flags/flag-list";
import { CHECKS, SEVERITIES, formatMeasured, formatStep } from "@/features/flags/format";
import { SeverityBadge } from "@/features/flags/severity";
import type { Severity } from "@/lib/api/types";
import { duration, ease, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { allFlags, showcaseFlag } from "./data";
import { FingerprintCard } from "./fingerprint-card";
import { readReport, recompute, trace } from "./lottie/animations";
import type { LottieAnimation } from "./lottie/build";
import { LottieFigure } from "./lottie/lottie-figure";

/** Section 4 (docs/ui-ux.md 4.4): bento cards 1, 2, 3 and 5. Card 4 waits for benchmark numbers. */
export function Bento() {
  return (
    <section id="features" aria-labelledby="features-title" className="py-24 md:py-36">
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <p className="text-sm font-medium text-faint">Features</p>
        <ReadAlong id="features-title" className="mt-3 max-w-2xl" text="Every flag can be traced" />
        <div className="mt-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
          <p className="type-lead max-w-xl text-muted-foreground">
            Flags from the two synthetic example reports, exactly as the engine raised them.
          </p>
          {/* The illustrations below loop, so the control that stops them sits right here (WCAG 2.2.2). */}
          <AmbientToggle />
        </div>
        <div className="mt-12 grid gap-4 lg:grid-cols-6">
          <Card className="lg:col-span-4" index={0} title="Filter flags" text="By severity and by check." figure={readReport}>
            <FilterCard />
          </Card>
          <Card
            className="lg:col-span-2"
            index={1}
            title="Calculation trace"
            text="Every step can be checked by hand, and copied."
            figure={trace}
          >
            <TraceCard />
          </Card>
          <Card
            className="lg:col-span-2"
            index={2}
            title="Error fingerprints"
            text="When a number is wrong, the engine tries known mistakes to reproduce it."
            figure={recompute}
          >
            <FingerprintCard />
          </Card>
          <Card
            className="lg:col-span-4"
            index={3}
            title="Pipeline"
            text="Only the extract step uses AI. Every number on a flag comes from the engine."
          >
            <PipelineCard />
          </Card>
        </div>
      </div>
    </section>
  );
}

/**
 * A card is a shell with a text header and its content in wells below (concentric 28 / 20px radii).
 * `figure` is a small looping illustration of the step the card is about.
 */
function Card({
  className,
  index,
  title,
  text,
  figure,
  children,
}: {
  className?: string;
  index: number;
  title: string;
  text: string;
  figure?: LottieAnimation;
  children: React.ReactNode;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 24 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.2 }}
      transition={{ duration: duration.normal, ease: ease.editorial, delay: index * stagger.editorial }}
      className={cn("min-w-0", className)}
    >
      <SpotlightCard className="flex h-full flex-col p-2">
        <div className="flex items-start justify-between gap-4 px-4 pt-4 pb-5">
          <div className="min-w-0">
            <h3 className="text-xl">{title}</h3>
            <p className="mt-1 text-[0.9375rem] text-muted-foreground">{text}</p>
          </div>
          {figure && <LottieFigure animation={figure} className="-mt-1 w-28" />}
        </div>
        {children}
      </SpotlightCard>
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
    <>
      <div className="flex flex-wrap gap-x-6 gap-y-2 px-4 pb-4">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Severity">
          {SEVERITIES.map((s) => (
            <FilterPill key={s} pressed={severities.has(s)} onClick={() => setSeverities(flip(severities, s))}>
              <SeverityBadge severity={s} className="h-auto bg-transparent px-0" />
            </FilterPill>
          ))}
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Check">
          {CHECK_CODES.map((c) => (
            <FilterPill key={c} pressed={checks.has(c)} onClick={() => setChecks(flip(checks, c))}>
              <span className="tabular" title={CHECKS[c]}>
                {c}
              </span>
            </FilterPill>
          ))}
        </div>
      </div>
      <ul className="well relative min-h-[17.5rem] flex-1 space-y-1 rounded-2xl p-2" aria-live="polite">
        <AnimatePresence mode="popLayout" initial={false}>
          {visible.map((f) => (
            <motion.li
              key={f.id}
              layout="position"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, x: -16 }}
              transition={spring.snappy}
              className="surface flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg px-3 py-2.5 text-sm"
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
        {visible.length === 0 && <li className="px-2 py-2 text-sm text-muted-foreground">No flags match</li>}
      </ul>
    </>
  );
}

const NODES = ["Read", "Extract", "Validate", "Recompute", "Explain"];
const NODE_NOTE = ["ingestion", "AI model", "anchors", "engine", "templates"];

/**
 * Card 2: the pipeline. A beam lights each node in turn, once when the card scrolls into view and
 * again on Replay. Nothing loops, so there is no moving content to pause (WCAG 2.2.2).
 */
function PipelineCard() {
  const ref = useRef<HTMLDivElement>(null);
  // 0 = not played yet; every increment replays one pass by remounting the animated list.
  const [pass, setPass] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        setPass((p) => p || 1);
        io.disconnect();
      },
      { threshold: 0.6 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={ref} className="well relative flex flex-1 items-center rounded-2xl px-4 pt-12 pb-6 sm:px-6">
      <button
        type="button"
        onClick={() => setPass((p) => p + 1)}
        className="hover-wash press absolute top-2 right-2 inline-flex h-8 items-center gap-1.5 rounded-full px-2.5 text-xs text-muted-foreground hover:text-foreground motion-reduce:hidden"
      >
        <RotateCcw aria-hidden className="size-3.5" />
        Replay
      </button>
      <ol key={pass} className="relative grid w-full grid-cols-2 gap-2 sm:grid-cols-5 sm:gap-3">
        <span aria-hidden className="absolute top-1/2 right-[10%] left-[10%] hidden h-px overflow-hidden bg-border sm:block">
          <span
            className={cn(
              "absolute inset-y-0 left-0 w-1/5 -translate-x-full bg-gradient-to-r from-transparent via-primary to-transparent",
              pass > 0 && "[animation:beam-move_3.8s_linear_both]",
            )}
          />
        </span>
        {NODES.map((n, i) => (
          <li
            key={n}
            className="surface relative rounded-xl px-2 py-3.5 text-center last:col-span-2 sm:last:col-span-1"
          >
            {/* The lit state is a layer whose opacity animates; the node itself never changes color. */}
            <span
              aria-hidden
              className={cn(
                "absolute -inset-px rounded-[inherit] border border-primary/70 bg-primary/8 opacity-0",
                pass > 0 && "[animation:node-lit_1s_ease-out_both]",
              )}
              style={{ animationDelay: `${i * 0.7}s` }}
            />
            <span className="relative block text-sm font-medium">{n}</span>
            <span className="relative block text-xs text-muted-foreground">{NODE_NOTE[i]}</span>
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
  // False while server rendering and hydrating, true afterwards.
  const isClient = useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );

  return (
    <>
      <motion.button
        ref={triggerRef}
        type="button"
        layoutId="trace-card"
        transition={spring.fluid}
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        whileHover={{ y: -2 }}
        whileTap={{ scale: 0.98 }}
        style={{ borderRadius: 20 }}
        className="well flex w-full min-w-0 flex-1 flex-col gap-3 p-4 text-left"
      >
        <span className="flex items-center justify-between gap-2">
          <SeverityBadge severity={flag.severity} />
          <span className="tabular text-xs text-faint">{flag.fingerprint?.code}</span>
        </span>
        <span className="block">
          <span className="block text-[0.9375rem] font-medium">
            <span className="tabular">{flag.check}</span> {CHECKS[flag.check]}
          </span>
          <span className="tabular mt-1 block text-xs text-muted-foreground">
            {flag.quantity}: {formatMeasured(flag.reported)} → {formatMeasured(flag.expected)}
          </span>
        </span>
        {/* A glimpse of the real trace; the dialog shows it in full. */}
        <span aria-hidden className="tabular block min-w-0 space-y-1 overflow-hidden text-xs text-faint [mask-image:linear-gradient(black_45%,transparent)]">
          {flag.trace.slice(0, 5).map((step, i) => {
            const { name, detail } = formatStep(step);
            return (
              <span key={i} className="block truncate">
                {i + 1}. {name}
                {detail && `: ${detail}`}
              </span>
            );
          })}
        </span>
        <span className="mt-auto inline-flex items-center gap-1 pt-2 text-[0.8125rem] font-medium">
          Open the trace <ArrowUpRight aria-hidden className="size-4" />
        </span>
      </motion.button>
      {/* In a portal: the card lifts with a transform, and a transformed ancestor would trap a fixed dialog. */}
      {isClient &&
        createPortal(
          <AnimatePresence>
            {open && (
              <TraceDialog
                onClose={() => {
                  setOpen(false);
                  triggerRef.current?.focus();
                }}
              />
            )}
          </AnimatePresence>,
          document.body,
        )}
    </>
  );
}

const noop = () => () => {};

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
        className="absolute inset-0 bg-black/70"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: duration.fast }}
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
        style={{ borderRadius: 28 }}
        className="surface-raised relative max-h-[85vh] w-full max-w-xl overflow-y-auto overscroll-contain p-2"
      >
        <div className="flex items-start justify-between gap-3 px-4 pt-3 pb-4">
          <div>
            <SeverityBadge severity={flag.severity} />
            <h3 id="trace-dialog-title" className="mt-2 text-xl">
              <span className="tabular text-[0.9em]">{flag.check}</span> {CHECKS[flag.check]}
            </h3>
          </div>
          <button
            type="button"
            data-autofocus
            onClick={onClose}
            aria-label="Close"
            className="hover-wash press flex size-9 shrink-0 items-center justify-center rounded-full text-muted-foreground"
          >
            <X aria-hidden className="size-4" />
          </button>
        </div>
        <div className="grid grid-cols-2 gap-2 pb-2 text-sm">
          <div className="well rounded-2xl px-4 py-3">
            <div className="text-xs text-faint">Reported</div>
            <div className="tabular mt-0.5">{formatMeasured(flag.reported)}</div>
          </div>
          <div className="well rounded-2xl px-4 py-3">
            <div className="text-xs text-faint">Expected</div>
            <div className="tabular mt-0.5">{formatMeasured(flag.expected)}</div>
          </div>
        </div>
        <FlagDetail flag={flag} />
      </motion.div>
    </div>
  );
}
