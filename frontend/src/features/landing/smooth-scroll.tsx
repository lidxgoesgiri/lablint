"use client";

import { useLenisScroll } from "@/hooks/use-lenis-scroll";

/** Lenis + ScrollTrigger for the landing page only; the app keeps native scroll. */
export function SmoothScroll() {
  useLenisScroll();
  return null;
}
