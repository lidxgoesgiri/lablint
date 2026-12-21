"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { ANIMATIONS, type FigureName } from "./animations";

// lottie-web only arrives when a figure is about to scroll into view.
const LottiePlayer = dynamic(() => import("./lottie-player"), { ssr: false });

/**
 * A decorative Lottie illustration (docs/ui-ux.md 4.4), in the colors of the theme on screen. It
 * loops slowly while it is on screen and waits where it is when it scrolls away. Under reduced
 * motion it shows the finished picture instead. The box keeps the animation's aspect ratio, so
 * nothing shifts when it loads.
 */
export function LottieFigure({ name, className }: { name: FigureName; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const { resolved } = useTheme();
  const animation = ANIMATIONS[resolved][name];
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
      {/* lottie-web keeps the colors it loaded with: a new theme gets a new player. */}
      {near && <LottiePlayer key={resolved} animation={animation} playing={visible && !reduced} still={reduced} />}
    </div>
  );
}
