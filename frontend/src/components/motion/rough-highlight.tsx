"use client";

import type { RoughAnnotation } from "rough-notation/lib/model";
import { useEffect, useRef, type ReactNode } from "react";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";

type Props = {
  children: ReactNode;
  /** Milliseconds to wait once it is in view, for example until a text reveal has finished. */
  delay?: number;
  className?: string;
};

/**
 * A hand-drawn highlighter stroke behind a keyword (rough-notation, docs/ui-ux.md 4.1). It draws
 * once, the first time the word scrolls into view; under reduced motion it is simply there.
 *
 * rough-notation always fills the full height of the element it annotates, which reads as a block.
 * So the stroke is drawn on an empty band over the lower part of the word instead, the way a real
 * marker is dragged across a line. The band is decoration: behind the text, hidden from assistive
 * technology. Its color and opacity live in globals.css (`.rough-annotation`), with the contrast math.
 */
export function RoughHighlight({ children, delay = 0, className }: Props) {
  const band = useRef<HTMLSpanElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const el = band.current;
    if (!el) return;
    let annotation: RoughAnnotation | null = null;
    let timer = 0;
    let disposed = false;

    const io = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        io.disconnect(); // once
        timer = window.setTimeout(
          async () => {
            const { annotate } = await import("rough-notation");
            if (disposed) return;
            // The library injects a <style> for its keyframes unless this flag exists. globals.css
            // already defines them, which keeps a strict style-src policy possible.
            (window as { __rno_kf_s?: unknown }).__rno_kf_s ??= true;
            annotation = annotate(el, { type: "highlight", animate: !reduced, animationDuration: 600, iterations: 2 });
            annotation.show();
            // The library re-measures by itself on resize and when the band changes size (font load).
            const svg = el.previousElementSibling;
            if (svg?.classList.contains("rough-annotation")) svg.setAttribute("aria-hidden", "true");
          },
          reduced ? 0 : delay,
        );
      },
      { threshold: 0.6 },
    );
    io.observe(el);

    return () => {
      disposed = true;
      io.disconnect();
      window.clearTimeout(timer);
      annotation?.remove();
    };
  }, [reduced, delay]);

  return (
    // One unbreakable box, so the band always lines up with the words it marks.
    <span className={cn("relative inline-block whitespace-nowrap", className)}>
      <span ref={band} aria-hidden className="absolute inset-x-0 top-[42%] bottom-[4%]" />
      {/* Positioned and after the band in the DOM, so the text paints on top of the stroke. */}
      <span className="relative">{children}</span>
    </span>
  );
}
