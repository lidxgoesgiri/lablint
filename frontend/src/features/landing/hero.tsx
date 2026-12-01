"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { EXAMPLE_RUN_ID } from "@/lib/api/runs-mock";
import { cn } from "@/lib/utils";
import { HeroSandbox } from "./hero-sandbox";

const LINES = ["Every number in", "your lab report,"];
const KEYWORD = "recomputed.";
const GLYPHS = "0123456789±σΔ";

/** Section 1 (docs/ui-ux.md 4.1). The headline is CSS-animated so it never waits for JS (LCP). */
export function Hero() {
  const ref = useRef<HTMLElement>(null);
  const tier = useDeviceTier();
  const reduced = useReducedMotion();
  const ambient = !tier.coarse && !tier.low && !reduced;

  useEffect(() => {
    const el = ref.current;
    if (!el || !ambient) return;
    let frame = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const r = el.getBoundingClientRect();
        el.style.setProperty("--mx", `${e.clientX - r.left}px`);
        el.style.setProperty("--my", `${e.clientY - r.top}px`);
      });
    };
    el.addEventListener("pointermove", move);
    return () => {
      el.removeEventListener("pointermove", move);
      cancelAnimationFrame(frame);
    };
  }, [ambient]);

  return (
    <section ref={ref} aria-labelledby="hero-title" className="relative isolate overflow-hidden pt-32 pb-24 [--mx:70%] [--my:30%]">
      {/* Diagnostic grid with a soft light that follows the pointer. */}
      <div
        aria-hidden
        className="absolute inset-0 -z-10 [background-image:linear-gradient(rgb(255_255_255/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(255_255_255/0.04)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black_30%,transparent_75%)]"
      />
      <div
        aria-hidden
        className="absolute inset-0 -z-10 bg-[radial-gradient(600px_circle_at_var(--mx)_var(--my),color-mix(in_oklch,var(--primary)_14%,transparent),transparent_70%)]"
      />
      <div className="mx-auto grid w-full max-w-7xl items-center gap-12 px-4 lg:grid-cols-[1.05fr_1fr]">
        <div>
          <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-border px-3 py-1 text-xs text-muted-foreground">
            For physics lab reports · pendulum and Ohm&apos;s law
          </p>
          <h1 id="hero-title" className="text-5xl font-semibold tracking-tight text-balance sm:text-6xl lg:text-7xl">
            {LINES.map((line, i) => (
              <span key={line} className="block overflow-hidden pb-1">
                <span className="hero-line block" style={{ animationDelay: `${i * 70}ms` }}>
                  {line}
                </span>
              </span>
            ))}
            <span className="block overflow-hidden pb-1">
              <span className="hero-line block text-primary" style={{ animationDelay: "140ms" }}>
                <Decrypt text={KEYWORD} enabled={!reduced} />
              </span>
            </span>
          </h1>
          <p className="mt-6 max-w-xl text-lg text-muted-foreground">
            An AI model only reads the structure of your report. A deterministic engine recomputes every mean,
            uncertainty, fit and conclusion, and shows the calculation trace behind each flag.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/check" className={cn(buttonVariants({ size: "lg" }), "h-11 px-5 text-base")}>
              Check a report
            </Link>
            <Link href={`/runs/${EXAMPLE_RUN_ID}`} className={cn(buttonVariants({ size: "lg", variant: "outline" }), "h-11 px-5 text-base")}>
              See an example
            </Link>
          </div>
        </div>
        <HeroSandbox />
      </div>
    </section>
  );
}

/** Short scramble on the keyword. The real word is always in the accessible name. */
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
  return (
    <span aria-label={text}>
      <span aria-hidden className="tabular-nums">
        {shown}
      </span>
    </span>
  );
}
