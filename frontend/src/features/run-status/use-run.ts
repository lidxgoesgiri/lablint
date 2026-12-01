"use client";

import { useQuery } from "@tanstack/react-query";
import { runsApi } from "@/lib/api/runs";
import type { RunStatus } from "@/lib/api/types";
import type { PillState } from "./status-pill";
import { issuesLabel } from "./status-pill";

const POLLING: RunStatus[] = ["uploaded", "ingesting", "extracting", "computing"];

/** Run status, polled every 2 s while the pipeline is working (ADR-8). */
export function useRun(id: string) {
  return useQuery({
    queryKey: ["run", id],
    queryFn: () => runsApi.getRun(id),
    refetchInterval: (query) => (query.state.data && POLLING.includes(query.state.data.status) ? 2000 : false),
    retry: false,
  });
}

export function pillFor(status: RunStatus | undefined, flagCount?: number): PillState {
  switch (status) {
    case undefined:
      return { kind: "busy", label: "Loading" };
    case "uploaded":
      return { kind: "busy", label: "Uploading" };
    case "ingesting":
      return { kind: "busy", label: "Reading" };
    case "extracting":
      return { kind: "busy", label: "Extracting" };
    case "awaiting_confirmation":
      return { kind: "review", label: "Needs review" };
    case "computing":
      return { kind: "busy", label: "Checking" };
    case "completed":
      if (flagCount === undefined) return { kind: "busy", label: "Loading flags" };
      return { kind: flagCount ? "issues" : "ok", label: issuesLabel(flagCount) };
    case "failed":
      return { kind: "failed", label: "Failed" };
  }
}
