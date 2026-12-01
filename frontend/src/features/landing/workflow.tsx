"use client";

import { AnimatePresence, animate, motion } from "motion/react";
import { Check } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { formatMeasured } from "@/features/flags/format";
import { SEVERITY_ICON, SEVERITY_TEXT } from "@/features/flags/severity";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { duration, ease, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { bandul, bandulLines, bandulStats } from "./data";

const STEPS = [
  {
    title: "Read",
    text: "Your DOCX, PDF, XLSX or CSV becomes a document model. Every line, table and cell gets a stable anchor.",
  },
  {
    title: "Extract",
    text: "An AI model reads the structure: quantities, formulas, claims and statements. A validator drops any item whose number is not written at its anchor.",
  },
  {
    title: "Recompute",
    text: "A deterministic, tested engine recomputes every claim. The AI only reads; the verdict always comes from code.",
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
    <section id="workflow" aria-labelledby="workflow-title" className="relative py-24">
      <div className="mx-auto max-w-7xl px-4">
        <h2 id="workflow-title" className="max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">
          The AI reads. The engine decides.
        </h2>
        <p className="mt-3 max-w-2xl text-muted-foreground">
          Four steps, shown on the same synthetic pendulum report as above.
        </p>
      </div>
      {pinned ? <PinnedWorkflow /> : <StackedWorkflow />}
    </section>
  );
}

function PinnedWorkflow() {
  const pinRef = useRef<HTMLDivElement>(null);
  const [phase, setPhase] = useState(0);

  useEffect(() => {
    const el = pinRef.current;
    if (!el) return;
    let revert = () => {};
    let cancelled = false;
    void Promise.all([import("gsap"), import("gsap/ScrollTrigger")]).then(([{ gsap }, { ScrollTrigger }]) => {
      if (cancelled) return;
      gsap.registerPlugin(ScrollTrigger);
      const ctx = gsap.context(() => {
        const state = { p: 0 };
        gsap.to(state, {
          p: 1,
          ease: "none",
          scrollTrigger: { trigger: el, start: "top top", end: "+=300%", pin: true, scrub: 0.8 },
          onUpdate: () => {
            el.style.setProperty("--p", String(state.p));
            setPhase(Math.min(3, Math.floor(state.p * 4)));
          },
        });
      }, el);
      revert = () => ctx.revert();
    });
    return () => {
      cancelled = true;
      revert();
    };
  }, []);

  return (
    <div ref={pinRef} className="[--p:0]">
      <div className="mx-auto grid min-h-screen max-w-7xl items-center gap-10 px-4 py-16 md:grid-cols-[minmax(0,22rem)_1fr]">
        <ol className="relative space-y-8 pl-8">
          {/* Tracing beam. */}
          <span aria-hidden className="absolute top-1 bottom-1 left-2.5 w-px bg-border" />
          <span
            aria-hidden
            className="absolute top-1 bottom-1 left-2.5 w-px origin-top bg-primary [transform:scaleY(var(--p))]"
          />
          {STEPS.map((s, i) => (
            <li
              key={s.title}
              aria-current={i === phase ? "step" : undefined}
              className={cn("relative transition-opacity duration-(--dur-fast)", i <= phase ? "opacity-100" : "opacity-40")}
            >
              <span
                aria-hidden
                className={cn(
                  "absolute top-0.5 -left-8 flex size-5 items-center justify-center rounded-full border text-[11px] tabular transition-colors duration-(--dur-fast)",
                  i <= phase ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background",
                )}
              >
                {i + 1}
              </span>
              <h3 className="font-medium">
                <span className="sr-only">Step {i + 1}: </span>
                {s.title}
              </h3>
              <p className="mt-1 text-sm text-muted-foreground">{s.text}</p>
            </li>
          ))}
        </ol>
        <Canvas phase={phase} />
      </div>
    </div>
  );
}

function StackedWorkflow() {
  return (
    <ol className="mx-auto mt-10 grid max-w-7xl gap-6 px-4">
      {STEPS.map((s, i) => (
        <motion.li
          key={s.title}
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: duration.normal, ease: ease.editorial }}
          className="grid gap-4 rounded-2xl border border-border bg-card p-4 md:grid-cols-[minmax(0,18rem)_1fr]"
        >
          <div>
            <h3 className="font-medium">
              <span className="tabular mr-2 text-primary">{i + 1}</span>
              {s.title}
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">{s.text}</p>
          </div>
          <Canvas phase={i} />
        </motion.li>
      ))}
    </ol>
  );
}

const KIND_LABEL = { claim: "claim", formula: "formula", statement: "statement", quantity: "quantity" } as const;

/** One visual that changes shape with the phase instead of swapping pictures. */
function Canvas({ phase }: { phase: number }) {
  const files = ["DOCX", "PDF", "XLSX", "CSV"];
  return (
    <figure aria-label={`Step ${phase + 1}: ${STEPS[phase].title}`} className="rounded-2xl border border-border bg-card p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {files.map((f) => (
          <span
            key={f}
            className={cn(
              "tabular rounded border px-1.5 py-0.5 text-[11px] transition-colors duration-(--dur-fast)",
              phase === 0 && f === "DOCX" ? "border-primary text-primary" : "border-border text-muted-foreground",
            )}
          >
            {f}
          </span>
        ))}
        <span className="ml-auto text-xs text-muted-foreground">{bandul.document.source.filename} · synthetic</span>
      </div>
      <ol className="space-y-1.5 text-[13px]">
        {bandulLines.map((line, i) => {
          const flag = line.flag;
          const Icon = flag ? SEVERITY_ICON[flag.severity] : null;
          const boxed = phase >= 2 && flag;
          // Only claims and statements get a verdict; formulas are inputs, not checked statements.
          const verdict = phase === 3 && (line.kind === "claim" || line.kind === "statement");
          return (
            <li key={line.id} className="relative flex items-start gap-2 px-2 py-1">
              <AnimatePresence>
                {boxed && (
                  <motion.span
                    aria-hidden
                    initial={{ opacity: 0, scale: 0.92 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ ...spring.snappy, delay: i * stagger.tight }}
                    className="absolute inset-0 rounded-md border border-sev-error/70 bg-sev-error/10"
                  />
                )}
              </AnimatePresence>
              <span className="relative w-20 shrink-0">
                <AnimatePresence mode="wait" initial={false}>
                  <motion.span
                    key={phase === 0 ? "id" : verdict ? "verdict" : "kind"}
                    initial={{ opacity: 0, y: 4 }}
                    animate={{ opacity: 1, y: 0, transition: { delay: i * stagger.tight } }}
                    exit={{ opacity: 0, y: -4 }}
                    className="tabular inline-flex items-center gap-1 text-[11px] text-muted-foreground"
                  >
                    {phase === 0 && line.id}
                    {phase > 0 && !verdict && KIND_LABEL[line.kind]}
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
                  <span className="tabular block text-[11px] text-sev-error">
                    {formatMeasured(flag.reported)} → {formatMeasured(flag.expected)}
                  </span>
                )}
              </span>
            </li>
          );
        })}
      </ol>
      <figcaption className="mt-3 flex min-h-8 items-center gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
        {phase === 0 && <>{bandul.document.elements.length} elements, each with a stable anchor</>}
        {phase === 1 && (
          <>
            {bandulStats.items} items read, each checked against the exact text at its anchor
          </>
        )}
        {phase === 2 && <>{bandulStats.flags} mismatches found by the engine</>}
        {phase === 3 && (
          <span className="inline-flex items-center gap-2 rounded-full border border-border px-3 py-1 text-foreground">
            <Counter value={bandulStats.claims} /> claims recomputed · {bandulStats.flags} flags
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
