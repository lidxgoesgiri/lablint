"use client";

import type { ReactNode } from "react";
import { useScrub } from "@/hooks/use-scrub";

/**
 * The hero's way out (docs/ui-ux.md 4.1). While it scrolls off, the copy lifts and dims, the
 * example shrinks a little and the backdrop lags behind; scroll back up and it all returns.
 * Only transform and opacity change, so the example and its buttons stay clickable throughout.
 */
export function HeroSection({ children }: { children: ReactNode }) {
  const ref = useScrub<HTMLElement>(({ gsap, root, small, low, scrub }) => {
    const exit = gsap.timeline({
      defaults: { ease: "none" },
      scrollTrigger: { trigger: root, start: "top top", end: "bottom top", scrub },
    });
    exit.to("[data-hero='copy']", { yPercent: small ? -8 : -15, opacity: 0.3 }, 0);
    exit.to("[data-hero='sandbox']", { scale: 0.94 }, 0);
    // The backdrop is the one purely decorative layer here, so weak devices keep it still.
    if (!low) exit.to("[data-hero='backdrop']", { yPercent: small ? 6 : 12 }, 0);
  });

  return (
    <section ref={ref} aria-labelledby="hero-title" className="relative isolate overflow-hidden pt-28 pb-20 md:pt-40 md:pb-28">
      {children}
    </section>
  );
}
