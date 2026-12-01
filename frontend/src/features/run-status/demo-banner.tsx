import { USE_MOCK_API } from "@/lib/api/runs";

/** Honest disclosure while the app runs on the fake API (hackathon rules 6.5 and 6.11). */
export function DemoBanner() {
  if (!USE_MOCK_API) return null;
  return (
    <p className="border-b border-sev-info/30 bg-sev-info/10 px-4 py-2 text-center text-xs">
      Demo mode: the backend is not connected yet. Every run shows engine output for a synthetic example report of
      the chosen lab, whatever file you upload.
    </p>
  );
}
