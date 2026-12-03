import type { Metadata } from "next";
import type { Batch } from "@/features/batch-dashboard/batch";
import { BatchDashboard } from "@/features/batch-dashboard/batch-dashboard";
import batch from "@/features/batch-dashboard/fixtures/demo-batch.json";

export const metadata: Metadata = {
  title: "Class dashboard · LabLint",
  description: "The class error map of a sample batch of 20 synthetic pendulum reports.",
};

// The one seeded batch (ADR-14): checked ahead of time, so this page is static and calls nothing.
export default function DemoBatchPage() {
  return <BatchDashboard batch={batch as Batch} />;
}
