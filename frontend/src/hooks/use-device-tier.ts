"use client";

import { useSyncExternalStore } from "react";

export type DeviceTier = {
  /** Touch screen: no cursor spotlight, no magnetic pull. */
  coarse: boolean;
  /** Below 768px: workflow section is not pinned. */
  small: boolean;
  /** hardwareConcurrency <= 4: static backgrounds, little backdrop blur. */
  low: boolean;
};

const SERVER: DeviceTier = { coarse: false, small: false, low: false };
let cached: DeviceTier = SERVER;

function read(): DeviceTier {
  const next: DeviceTier = {
    coarse: window.matchMedia("(pointer: coarse)").matches,
    small: window.matchMedia("(max-width: 767px)").matches,
    low: (navigator.hardwareConcurrency ?? 8) <= 4,
  };
  if (next.coarse !== cached.coarse || next.small !== cached.small || next.low !== cached.low) {
    cached = next;
  }
  return cached;
}

function subscribe(onChange: () => void) {
  const queries = ["(pointer: coarse)", "(max-width: 767px)"].map((q) => window.matchMedia(q));
  queries.forEach((q) => q.addEventListener("change", onChange));
  return () => queries.forEach((q) => q.removeEventListener("change", onChange));
}

/** Degradation tier from docs/ui-ux.md 7.2. Server render assumes a capable desktop. */
export function useDeviceTier(): DeviceTier {
  return useSyncExternalStore(subscribe, read, () => SERVER);
}
