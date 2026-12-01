"use client";

import { useRef } from "react";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { cn } from "@/lib/utils";

/** Hairline border that lights up under the pointer (docs/ui-ux.md 2). Off on touch screens. */
export function SpotlightCard({ className, children }: { className?: string; children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const tier = useDeviceTier();
  return (
    <div
      ref={ref}
      onPointerMove={(e) => {
        const el = ref.current;
        if (!el || tier.coarse) return;
        const r = el.getBoundingClientRect();
        el.style.setProperty("--sx", `${e.clientX - r.left}px`);
        el.style.setProperty("--sy", `${e.clientY - r.top}px`);
      }}
      className={cn("group/spot relative rounded-2xl border border-border bg-card", className)}
    >
      {!tier.coarse && (
        <span
          aria-hidden
          className="pointer-events-none absolute -inset-px rounded-[inherit] p-px opacity-0 transition-opacity duration-(--dur-fast) [mask:linear-gradient(#000_0_0)_content-box_exclude,linear-gradient(#000_0_0)] [background:radial-gradient(240px_circle_at_var(--sx,50%)_var(--sy,50%),color-mix(in_oklch,var(--primary)_70%,transparent),transparent_70%)] group-hover/spot:opacity-100"
        />
      )}
      {children}
    </div>
  );
}
