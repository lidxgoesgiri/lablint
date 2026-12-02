import { Info } from "lucide-react";
import { USE_MOCK_API } from "@/lib/api/runs";

/** Honest disclosure whenever the app runs on the fake API (hackathon rules 6.5 and 6.11). */
export function DemoBanner() {
  if (!USE_MOCK_API) return null;
  return (
    <div className="mx-auto w-full max-w-7xl px-4 pt-4 sm:px-6">
      <p className="surface flex items-start gap-2.5 rounded-2xl px-4 py-3 text-[0.8125rem] leading-relaxed text-muted-foreground">
        <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-sev-info" />
        <span>
          <strong className="font-medium text-foreground">Demo mode.</strong> This build is not connected to the
          backend, so every run shows engine output for a synthetic example report of the chosen lab, whatever file you
          upload.
        </span>
      </p>
    </div>
  );
}
