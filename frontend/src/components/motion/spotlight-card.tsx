"use client";

import { motion } from "motion/react";
import { useRef } from "react";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

// A fixed-size light that follows the pointer with a transform; the gradient itself never repaints.
const LIGHT =
  "absolute top-0 left-0 rounded-full [transform:translate3d(calc(var(--sx,-100rem)-50%),calc(var(--sy,-100rem)-50%),0)]";

/**
 * Layered card (docs/ui-ux.md 2): hairline border, inner highlight, a border that lights up under
 * the pointer, and an interruptible spring lift on hover. Spotlight and lift are off on touch
 * screens; MotionConfig turns the lift off with reduced motion.
 */
export function SpotlightCard({
  className,
  children,
  lift = true,
}: {
  className?: string;
  children: React.ReactNode;
  lift?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const tier = useDeviceTier();
  const pointer = !tier.coarse;
  return (
    <motion.div
      ref={ref}
      whileHover={lift && pointer ? { y: -3 } : undefined}
      transition={spring.tactile}
      onPointerMove={(e) => {
        const el = ref.current;
        if (!el || !pointer) return;
        const r = el.getBoundingClientRect();
        el.style.setProperty("--sx", `${e.clientX - r.left}px`);
        el.style.setProperty("--sy", `${e.clientY - r.top}px`);
      }}
      className={cn("group/spot surface relative rounded-3xl", className)}
    >
      {pointer && (
        <>
          {/* Border: only the 1px ring of this layer is visible, lit where the light passes under it. */}
          <span
            aria-hidden
            className="pointer-events-none absolute -inset-px overflow-hidden rounded-[inherit] p-px opacity-0 transition-opacity duration-(--dur-fast) [mask:linear-gradient(#000_0_0)_content-box_exclude,linear-gradient(#000_0_0)] group-hover/spot:opacity-100"
          >
            <span className={cn(LIGHT, "size-80 bg-[radial-gradient(closest-side,rgb(255_244_230/0.55),transparent)]")} />
          </span>
          <span
            aria-hidden
            className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit] opacity-0 transition-opacity duration-(--dur-fast) group-hover/spot:opacity-100"
          >
            <span className={cn(LIGHT, "size-[36rem] bg-[radial-gradient(closest-side,rgb(255_244_230/0.04),transparent)]")} />
          </span>
        </>
      )}
      {children}
    </motion.div>
  );
}
