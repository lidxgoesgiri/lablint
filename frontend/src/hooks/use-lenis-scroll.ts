"use client";

import { useEffect } from "react";
import { useReducedMotion } from "./use-reduced-motion";

/**
 * Lenis smooth scroll driven by the GSAP ticker, so ScrollTrigger stays in sync.
 * Off with reduced motion: native scroll, nothing pinned or scrubbed (docs/ui-ux.md 7.3).
 */
export function useLenisScroll(): void {
  const reduced = useReducedMotion();

  useEffect(() => {
    if (reduced) return;
    let cancelled = false;
    let cleanup = () => {};
    // Loaded lazily: GSAP is not needed to paint the hero (docs/ui-ux.md 7.1).
    void Promise.all([import("lenis"), import("gsap"), import("gsap/ScrollTrigger")]).then(
      ([{ default: Lenis }, { gsap }, { ScrollTrigger }]) => {
        if (cancelled) return;
        gsap.registerPlugin(ScrollTrigger);
        const lenis = new Lenis({ anchors: true });
        const tick = (time: number) => lenis.raf(time * 1000);
        lenis.on("scroll", ScrollTrigger.update);
        gsap.ticker.add(tick);
        gsap.ticker.lagSmoothing(0);
        cleanup = () => {
          gsap.ticker.remove(tick);
          lenis.destroy();
        };
      },
    );
    return () => {
      cancelled = true;
      cleanup();
    };
  }, [reduced]);
}
