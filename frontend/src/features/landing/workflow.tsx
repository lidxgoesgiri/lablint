"use client";

import { AnimatePresence, animate, motion } from "motion/react";
import { Check } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ReadAlong } from "@/components/motion/read-along";
import { formatMeasured } from "@/features/flags/format";
import { SEVERITY_BORDER, SEVERITY_ICON, SEVERITY_TEXT, SEVERITY_TINT } from "@/features/flags/severity";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { useScrub } from "@/hooks/use-scrub";
import { duration, ease, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { bandul, bandulLines, bandulStats, showcaseFilename } from "./data";

const STEPS = [
  {
    title: "Read",
    text: "Your DOCX, PDF, XLSX or CSV becomes a document model. Every line, table and cell gets a stable anchor.",
  },
  {
    title: "Extract",
    text: "An AI model reads the quantities, formulas, claims and statements, and writes down how each result is computed. A validator drops any item whose number is not written at its anchor.",
  },
  {
    title: "Recompute",
    text: "A deterministic, tested engine recomputes every claim it can. The AI never does the arithmetic, and a result it doubts has to be worked out again without seeing the number.",
  },
  {
    title: "Explain",
    text: "Claims that hold get a check. Wrong ones stay flagged, with the expected value, the calculation trace and an error fingerprint.",
  },
];

/** Section 3 (docs/ui-ux.md 4.3): pinned and scrubbed on desktop, stacked cards otherwise. */
export function Workflow() {
  const tier = useDeviceTier();
  const reduced = useReducedMotion();
  const pinned = !tier.small && !reduced;
  return (
    <section id="workflow" aria-labelledby="workflow-title" className="relative py-24 md:py-36">
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <p className="text-sm font-medium text-faint">How it works</p>
        <ReadAlong id="workflow-title" className="mt-3 max-w-2xl" text="The AI reads. The engine computes." highlight="computes." />
        <p className="type-lead mt-4 max-w-xl text-muted-foreground">
          Four steps, shown on the same synthetic pendulum report as above.
        </p>
      </div>
      {pinned ? <PinnedWorkflow /> : <StackedWorkflow />}
    </section>
  );
}

function PinnedWorkflow() {
  const [phase, setPhase] = useState(0);
  const pinRef = useScrub<HTMLDivElement>(({ gsap, root, small, scrub }) => {
    // Small screens get the stacked version; when the page is that narrow this one is on its way out.
    if (small) return;
    const state = { p: 0 };
    gsap.to(state, {
      p: 1,
      ease: "none",
      scrollTrigger: { trigger: root, start: "top top", end: "+=300%", pin: true, scrub },
      onUpdate: () => {
        const at = state.p * STEPS.length;
        const step = Math.min(STEPS.length - 1, Math.floor(at));
        // How far the scroll is from the nearest change of step, as a share of one step: the canvas
        // dips while a change is close and has settled again a fifth of a step later.
        const since = step > 0 ? at - step : 1;
        const until = step < STEPS.length - 1 ? step + 1 - at : 1;
        root.style.setProperty("--p", String(state.p));
        root.style.setProperty("--settle", Math.min(1, Math.min(since, until) / 0.2).toFixed(3));
        setPhase(step);
      },
    });
  });

  return (
    <div ref={pinRef} className="[--p:0]">
      <div className="mx-auto grid min-h-screen max-w-7xl items-center gap-12 px-4 py-20 sm:px-6 md:grid-cols-[minmax(0,23rem)_1fr]">
        <ol className="relative space-y-9 pl-12">
          {/* Tracing beam: the filled part scales with scroll progress. */}
          <span aria-hidden className="absolute top-2 bottom-2 left-3.5 w-0.5 -translate-x-1/2 rounded-full bg-border" />
          <span
            aria-hidden
            className="absolute top-2 bottom-2 left-3.5 w-0.5 origin-top -translate-x-1/2 rounded-full bg-primary [transform:scaleY(var(--p))]"
          />
          {STEPS.map((s, i) => {
            const reached = i <= phase;
            return (
              <li
                key={s.title}
                aria-current={i === phase ? "step" : undefined}
                // A step ahead of the scroll is dimmed. Its text still keeps 4.5:1 over the particle
                // field behind the section (`field-cover` in globals.css): at 75% in the dark theme,
                // at 85% in the light one.
                className={cn("relative transition-opacity duration-(--dur-fast)", reached ? "opacity-100" : "opacity-85 dark:opacity-75")}
              >
                <StepNumber n={i + 1} reached={reached} className="absolute top-0 -left-12" />
                <h3 className="text-xl">
                  <span className="sr-only">Step {i + 1}: </span>
                  {s.title}
                </h3>
                <p className="mt-1.5 text-[0.9375rem] leading-relaxed text-muted-foreground">{s.text}</p>
              </li>
            );
          })}
        </ol>
        <Canvas phase={phase} />
      </div>
    </div>
  );
}

/** Numbered marker. The fill is a layer that fades in, so reaching a step never animates a color. */
function StepNumber({ n, reached, className }: { n: number; reached: boolean; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "tabular relative flex size-7 items-center justify-center overflow-hidden rounded-full border border-border bg-surface text-xs",
        reached ? "text-primary-foreground" : "text-muted-foreground",
        className,
      )}
    >
      <span
        className={cn(
          "absolute inset-0 bg-primary transition-opacity duration-(--dur-fast)",
          reached ? "opacity-100" : "opacity-0",
        )}
      />
      <span className="relative">{n}</span>
    </span>
  );
}

function StackedWorkflow() {
  const ref = useScrub<HTMLOListElement>(({ gsap, root, scrub }) => {
    // One trigger per step, so every card comes up as it arrives, however tall the ones above are.
    for (const step of root.querySelectorAll(":scope > li")) {
      gsap.fromTo(
        step.firstElementChild,
        { y: 40, opacity: 0 },
        { y: 0, opacity: 1, ease: "none", scrollTrigger: { trigger: step, start: "top 94%", end: "top 66%", scrub } },
      );
    }
  });

  return (
    <ol ref={ref} className="mx-auto mt-12 grid max-w-7xl gap-12 px-4 sm:px-6">
      {STEPS.map((s, i) => (
        // The item stays where it is and is the trigger. What moves is the layer inside it.
        <li key={s.title}>
          <div data-reveal className="grid gap-5 md:grid-cols-[minmax(0,20rem)_1fr] md:gap-10">
            <div>
              <h3 className="flex items-center gap-3 text-xl">
                <StepNumber n={i + 1} reached />
                {s.title}
              </h3>
              <p className="mt-2 text-[0.9375rem] leading-relaxed text-muted-foreground">{s.text}</p>
            </div>
            <Canvas phase={i} />
          </div>
        </li>
      ))}
    </ol>
  );
}

const FILES = ["DOCX", "PDF", "XLSX", "CSV"];

/**
 * One visual that changes shape with the phase instead of swapping pictures.
 *
 * When pinned, `--settle` (0 right at a change of step, 1 once the scroll is a fifth of a step
 * away from it) dims and lowers the content a little around every change, so a step never just
 * jumps in. Stacked, the variable is not set and the content stays put.
 */
function Canvas({ phase }: { phase: number }) {
  return (
    <figure aria-label={`Step ${phase + 1}: ${STEPS[phase].title}`} className="surface-raised min-w-0 rounded-3xl p-2">
      <div className="flex flex-wrap items-center gap-1.5 px-3 pt-2 pb-3">
        {FILES.map((f) => (
          <span
            key={f}
            className={cn(
              "tabular rounded-md border px-1.5 py-0.5 text-xs",
              phase === 0 && f === "DOCX" ? "border-primary/70 text-foreground" : "border-border text-faint",
            )}
          >
            {f}
          </span>
        ))}
        <span className="ml-auto text-xs text-faint">{showcaseFilename}, synthetic</span>
      </div>
      <div className="well overflow-hidden rounded-2xl p-2">
        <ol
          translate="no"
          className="space-y-1 text-[0.8125rem] opacity-[calc(0.4_+_0.6*var(--settle,1))] [transform:translateY(calc((1_-_var(--settle,1))*8px))]"
        >
          {bandulLines.map((line, i) => {
            const flag = line.flag;
            const Icon = flag ? SEVERITY_ICON[flag.severity] : null;
            const boxed = phase >= 2 && flag;
            // Only claims and statements get a verdict; formulas are inputs, not checked statements.
            const verdict = phase === 3 && (line.kind === "claim" || line.kind === "statement");
            return (
              <li key={line.id} className="relative flex items-start gap-2 px-2 py-1.5">
                <AnimatePresence>
                  {boxed && (
                    <motion.span
                      aria-hidden
                      initial={{ opacity: 0, scale: 0.94 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0 }}
                      transition={{ ...spring.snappy, delay: i * stagger.tight }}
                      className={cn("absolute inset-0 rounded-lg border", SEVERITY_BORDER[flag.severity], SEVERITY_TINT[flag.severity])}
                    />
                  )}
                </AnimatePresence>
                <span className="relative w-20 shrink-0 pt-px">
                  <AnimatePresence mode="wait" initial={false}>
                    <motion.span
                      key={phase === 0 ? "id" : verdict ? "verdict" : "kind"}
                      initial={{ opacity: 0, y: 4 }}
                      animate={{ opacity: 1, y: 0, transition: { delay: i * stagger.tight } }}
                      exit={{ opacity: 0, y: -4 }}
                      className="tabular inline-flex items-center gap-1 text-xs text-faint"
                    >
                      {phase === 0 && line.id}
                      {phase > 0 && !verdict && line.kind}
                      {verdict &&
                        (Icon && flag ? (
                          <span className={cn("inline-flex items-center gap-1", SEVERITY_TEXT[flag.severity])}>
                            <Icon aria-hidden className="size-3.5" /> {flag.check}
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-ok">
                            <Check aria-hidden className="size-3.5" /> holds
                          </span>
                        ))}
                    </motion.span>
                  </AnimatePresence>
                </span>
                <span className="relative min-w-0">
                  {line.text}
                  {boxed && phase === 2 && flag.reported && flag.expected && (
                    <span className={cn("tabular block text-xs", SEVERITY_TEXT[flag.severity])}>
                      {formatMeasured(flag.reported)} → {formatMeasured(flag.expected)}
                    </span>
                  )}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
      <figcaption className="flex min-h-12 items-center px-3 py-2 text-[0.8125rem] text-muted-foreground opacity-[calc(0.4_+_0.6*var(--settle,1))]">
        {phase === 0 && <>{bandul.document.elements.length} elements, each with a stable anchor</>}
        {phase === 1 && <>{bandulStats.items} items read, each checked against the exact text at its anchor</>}
        {phase === 2 && <>{bandulStats.flags} mismatches found by the engine</>}
        {phase === 3 && (
          <span className="text-foreground">
            <Counter value={bandulStats.claims} /> claims recomputed, {bandulStats.flags} flags
          </span>
        )}
      </figcaption>
    </figure>
  );
}

function Counter({ value }: { value: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const reduced = useReducedMotion();
  useEffect(() => {
    const node = ref.current;
    if (!node || reduced) return;
    const controls = animate(0, value, {
      duration: duration.cinematic,
      ease: ease.editorial,
      onUpdate: (v) => {
        node.textContent = String(Math.round(v));
      },
    });
    return () => controls.stop();
  }, [value, reduced]);
  return (
    <span ref={ref} className="tabular">
      {value}
    </span>
  );
}
