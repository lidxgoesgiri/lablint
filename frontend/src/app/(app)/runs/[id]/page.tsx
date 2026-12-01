import type { Metadata } from "next";
import { Suspense } from "react";
import { RunSkeleton } from "@/features/run-status/run-skeleton";
import { RunView } from "@/features/run-status/run-view";

export const metadata: Metadata = { title: "Check run · LabLint", robots: { index: false } };

export default function RunPage() {
  // The run id is only known at request time, so the view reads it under Suspense (cacheComponents).
  return (
    <Suspense fallback={<RunSkeleton />}>
      <RunView />
    </Suspense>
  );
}
