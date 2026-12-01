// Single source of truth for motion (docs/ui-ux.md section 3). Every component uses these.
import type { Transition } from "motion/react";

export const spring = {
  /** Button tap, toggle, tab pill, badge morph */
  snappy: { type: "spring", stiffness: 450, damping: 32, mass: 0.8 },
  /** Dropdown, popover, tooltip, inline action bar */
  tactile: { type: "spring", stiffness: 340, damping: 26, mass: 0.9 },
  /** Morphing dialog, expandable card, drawer */
  fluid: { type: "spring", stiffness: 240, damping: 28, mass: 1.0 },
  /** Magnetic CTA */
  magnetic: { type: "spring", stiffness: 180, damping: 18, mass: 0.6 },
} as const satisfies Record<string, Transition>;

export const ease = {
  editorial: [0.22, 1, 0.36, 1],
  sharp: [0.2, 0, 0, 1],
} as const;

/** Seconds, as Motion expects. CSS mirrors these in globals.css (--dur-*). */
export const duration = {
  instant: 0.12,
  fast: 0.22,
  normal: 0.45,
  cinematic: 0.75,
} as const;

/** Seconds between items. */
export const stagger = {
  tight: 0.035,
  editorial: 0.07,
} as const;
