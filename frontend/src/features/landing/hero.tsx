"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { EXAMPLE_RUN_ID } from "@/lib/api/runs-mock";
import { HeroSandbox } from "./hero-sandbox";

const LINES = ["Every number in", "your lab report,"];
const KEYWORD = "recomputed.";
const GLYPHS = "0123456789±σΔ";

/** Section 1 (docs/ui-ux.md 4.1). The headline is CSS-animated so it never waits for JS (LCP). */
export function Hero() {
  const ref = useRef<HTMLElement>(null);
  const light = useRef<HTMLDivElement>(null);
  const tier = useDeviceTier();
  const reduced = useReducedMotion();
  const ambient = !tier.coarse && !tier.low && !reduced;

  useEffect(() => {
    const el = ref.current;
    const lamp = light.current;
    if (!el || !lamp || !ambient) return;
    let frame = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const r = el.getBoundingClientRect();
        // The light is a fixed-size layer moved with a transform, so following the pointer never repaints.
        lamp.style.transform = `translate3d(${e.clientX - r.left}px, ${e.clientY - r.top}px, 0)`;
      });
    };
    el.addEventListener("pointermove", move);
    return () => {
      el.removeEventListener("pointermove", move);
      cancelAnimationFrame(frame);
    };
  }, [ambient]);

  return (
    <section ref={ref} aria-labelledby="hero-title" className="relative isolate overflow-hidden pt-28 pb-20 md:pt-40 md:pb-28">
      {/* Graph-paper grid with a soft desk-lamp light that drifts after the pointer. */}
      <div
        aria-hidden
        className="absolute inset-0 -z-10 [background-image:linear-gradient(rgb(255_244_230/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(255_244_230/0.04)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black_30%,transparent_75%)]"
      />
      <div
        ref={light}
        aria-hidden
        style={{ transform: "translate3d(70vw, 240px, 0)" }}
        className="absolute top-0 left-0 -z-10 transition-transform duration-500 ease-out will-change-transform"
      >
        <div className="size-[56rem] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[radial-gradient(closest-side,rgb(255_244_230/0.075),transparent)]" />
      </div>

      <div className="mx-auto grid w-full max-w-7xl items-center gap-x-12 gap-y-14 px-4 sm:px-6 lg:grid-cols-[1.05fr_1fr]">
        <div className="min-w-0">
          <p className="mb-6 inline-flex items-center rounded-full border border-border bg-surface px-3 py-1 text-[0.8125rem] text-muted-foreground">
            For physics lab reports: pendulum and Ohm&apos;s law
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
