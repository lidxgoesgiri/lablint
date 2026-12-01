"use client";

import { useReducedMotion as useMotionReducedMotion } from "motion/react";

/** True when the OS asks for reduced motion (docs/ui-ux.md 7.3). */
export function useReducedMotion(): boolean {
  return useMotionReducedMotion() ?? false;
}
