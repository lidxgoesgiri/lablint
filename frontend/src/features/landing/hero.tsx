"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { EXAMPLE_RUN_ID } from "@/lib/api/runs-mock";
import { HeroBackdrop } from "./hero-backdrop";
import { HeroSandbox } from "./hero-sandbox";

const LINES = ["Every number in", "your lab report,"];
const KEYWORD = "recomputed.";
const GLYPHS = "0123456789±σΔ";

/** Section 1 (docs/ui-ux.md 4.1). The headline is CSS-animated so it never waits for JS (LCP). */
export function Hero() {
  const reduced = useReducedMotion();

  return (
    <section aria-labelledby="hero-title" className="relative isolate overflow-hidden pt-28 pb-20 md:pt-40 md:pb-28">
      <div className="mx-auto grid w-full max-w-7xl items-center gap-x-12 gap-y-14 px-4 sm:px-6 lg:grid-cols-[1.05fr_1fr]">
        <div className="min-w-0">
          <p className="mb-6 inline-flex items-center rounded-full border border-border bg-surface px-3 py-1 text-[0.8125rem] text-muted-foreground">
            For physics lab reports: pendulum and Ohm’s law
          </p>
          <h1 id="hero-title" className="type-display">
            {LINES.map((line, i) => (
              <span key={line} className="-mx-3 block overflow-hidden px-3 pb-[0.08em]">
                <span className="hero-line block" style={{ animationDelay: `${i * 70}ms` }}>
                  {line}
                </span>
              </span>
            ))}
            <span className="-mx-3 block overflow-hidden px-3 pb-[0.12em]">
              <span className="hero-line block" style={{ animationDelay: "140ms" }}>
                {/* The keyword is shaded like a number the scan has read. */}
                <span className="relative isolate inline-block text-primary">
                  <span aria-hidden className="absolute -inset-x-2.5 inset-y-[0.06em] -z-10 rounded-[0.22em] bg-primary/12" />
                  <Decrypt text={KEYWORD} enabled={!reduced} />
                </span>
              </span>
            </span>
          </h1>
          <p className="type-lead mt-7 max-w-[34rem] text-muted-foreground">
            An AI model only reads the structure of your report. A deterministic engine recomputes every mean,
            uncertainty, fit and conclusion, and shows the calculation behind each flag.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <Link href="/check" className={buttonVariants({ size: "lg" })}>
              Check a report
            </Link>
            <Link href={`/runs/${EXAMPLE_RUN_ID}`} className={buttonVariants({ size: "lg", variant: "outline" })}>
              See an example
            </Link>
          </div>
        </div>
        <HeroSandbox />
      </div>
      {/* Last in the section, so its pause control comes after the hero's own actions in the tab order. */}
      <HeroBackdrop />
    </section>
  );
}

/** Short scramble on the keyword. Screen readers always get the real word. */
function Decrypt({ text, enabled }: { text: string; enabled: boolean }) {
  const [shown, setShown] = useState(text);
  useEffect(() => {
    if (!enabled) return;
    const start = performance.now();
    const total = 520;
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / total);
      const fixed = Math.floor(t * text.length);
      setShown(
        text
          .split("")
          .map((c, i) => (i < fixed || c === "." ? c : GLYPHS[Math.floor(Math.random() * GLYPHS.length)]))
          .join(""),
      );
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [text, enabled]);
  // The real word keeps its place (and its width) while the scramble runs on top of it.
  const scrambling = shown !== text;
  return (
    <span className="relative inline-block">
      <span className={scrambling ? "opacity-0" : undefined}>{text}</span>
      {scrambling && (
        <span aria-hidden className="absolute inset-0 whitespace-nowrap">
          {shown}
        </span>
      )}
    </span>
  );
}
