"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import { useAmbientPaused } from "@/hooks/use-ambient-motion";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";
import type { LottieAnimation } from "./build";

// lottie-web only arrives when a figure is about to scroll into view.
const LottiePlayer = dynamic(() => import("./lottie-player"), { ssr: false });

/**
 * A decorative Lottie illustration (docs/ui-ux.md 4.4). It loops slowly while it is on screen and
 * waits where it is when it scrolls away. Under reduced motion, or once the visitor pauses motion,
 * it shows the finished picture instead: a drawing frozen halfway would look broken. The box keeps
 * the animation's aspect ratio, so nothing shifts when it loads.
 */
export function LottieFigure({ animation, className }: { animation: LottieAnimation; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const paused = useAmbientPaused();
  const [near, setNear] = useState(false);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    // Load a little before it is visible; play only while it actually is.
    const loader = new IntersectionObserver(([entry]) => entry.isIntersecting && setNear(true), { rootMargin: "400px" });
    const viewer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    loader.observe(el);
    viewer.observe(el);
    return () => {
      loader.disconnect();
      viewer.disconnect();
    };
  }, []);

  return (
    <div
      ref={ref}
      aria-hidden
      style={{ aspectRatio: `${animation.w} / ${animation.h}` }}
      className={cn("pointer-events-none shrink-0", className)}
    >
      {near && <LottiePlayer animation={animation} playing={visible && !paused && !reduced} still={reduced || paused} />}
    </div>
  );
}
