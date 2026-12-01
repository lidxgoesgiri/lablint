"use client";

import { useSyncExternalStore } from "react";

// The ambient loops (hero network, feature illustrations) start by themselves and run for as long
// as they are on screen, so the visitor gets one switch that pauses all of them (WCAG 2.2.2).
let paused = false;
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** True once the visitor has paused ambient motion. Lives for the page, not across visits. */
export function useAmbientPaused(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => paused,
    () => false,
  );
}

export function setAmbientPaused(next: boolean) {
  paused = next;
  listeners.forEach((listener) => listener());
}
