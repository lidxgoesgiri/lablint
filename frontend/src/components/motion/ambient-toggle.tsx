"use client";

import { Pause, Play } from "lucide-react";
import { setAmbientPaused, useAmbientPaused } from "@/hooks/use-ambient-motion";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";

/** Pauses and resumes every ambient loop on the page. Hidden when reduced motion already stops them. */
export function AmbientToggle({ className }: { className?: string }) {
  const paused = useAmbientPaused();
  const reduced = useReducedMotion();
  if (reduced) return null;
  const Icon = paused ? Play : Pause;
  return (
    <button
      type="button"
      onClick={() => setAmbientPaused(!paused)}
      className={cn(
        "hover-wash press inline-flex h-8 items-center gap-1.5 rounded-full px-2.5 text-xs text-muted-foreground hover:text-foreground",
        className,
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {paused ? "Play motion" : "Pause motion"}
    </button>
  );
}
