"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CircleAlert } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { Button, buttonVariants } from "@/components/ui/button";
import { runsApi } from "@/lib/api/runs";
import { ApiError } from "@/lib/api/runs-http";
import { EXAMPLE_RUN_ID } from "@/lib/api/runs-mock";
import type { ClaimGraph, Claims, RunStatus } from "@/lib/api/types";
import { ConfirmScreen } from "@/features/claim-review/confirm-screen";
import { noFlags } from "@/features/flags/no-flags";
import { ResultsView } from "@/features/flags/results-view";
import { uncheckedOf } from "@/features/flags/unchecked";
import { duration, spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { PanelsSkeleton } from "./run-skeleton";
import { StatusPill, type PillState } from "./status-pill";
import { pillFor, useRun } from "./use-run";

const STEPS: { status: RunStatus; label: string }[] = [
  { status: "uploaded", label: "Upload" },
  { status: "ingesting", label: "Read the document" },
  { status: "extracting", label: "Read the structure (AI)" },
  { status: "awaiting_confirmation", label: "You confirm" },
  { status: "computing", label: "Recompute (engine)" },
  { status: "completed", label: "Results" },
];

const NO_CLAIMS: Claims = { graph: { version: 1, quantities: [], formulas: [], claims: [], statements: [] }, rejected: [] };

/** One run, from status polling through confirmation to results. */
export function RunView() {
  const { id } = useParams<{ id: string }>();
  const run = useRun(id);
  const status = run.data?.status;
  // Extraction failed, but the report was read: the claims can still be entered by hand (PRD 8.4).
  const manual = status === "failed" && run.data?.editable === true;
  // The model's daily allowance ran out. Nobody did anything wrong, so it reads as a notice.
  const quota = manual && run.data?.error?.code === "quota_exhausted";
  const reviewing = status === "awaiting_confirmation" || manual;

  const document = useQuery({
    queryKey: ["run", id, "document"],
    queryFn: () => runsApi.getDocument(id),
    enabled: reviewing || status === "completed",
    staleTime: Infinity,
  });
  const claims = useQuery({
    queryKey: ["run", id, "claims"],
    // With nothing extracted and nothing saved yet, the API has no claims: start from none.
    queryFn: () =>
      runsApi.getClaims(id).catch((error: unknown) => {
        if (manual && error instanceof ApiError && error.problem.code === "not_ready") return NO_CLAIMS;
        throw error;
      }),
    // Still needed with the results: they say what the validators left out of the check.
    enabled: reviewing || status === "completed",
  });
  const flags = useQuery({
    queryKey: ["run", id, "flags"],
    queryFn: () => runsApi.getFlags(id),
    enabled: status === "completed",
  });
  const matches = useQuery({
    queryKey: ["run", id, "matches"],
    // An older API has none, and the flags are worth showing without them.
    queryFn: () => runsApi.getMatches(id).catch(() => null),
    enabled: status === "completed",
  });
  const results =
    status === "completed" && document.data && claims.data && flags.data && matches.data !== undefined
      ? { document: document.data, claims: claims.data, flags: flags.data, matches: matches.data }
      : null;

  const client = useQueryClient();
  const confirm = useMutation({
    mutationFn: async (graph: ClaimGraph) => {
      await runsApi.saveClaims(id, graph);
      return runsApi.confirm(id);
    },
    onSuccess: (next) => client.setQueryData(["run", id], next),
  });

  let pill: PillState = pillFor(status, results?.flags.length);
  if (quota) pill = { kind: "idle", label: "Daily limit reached" };
  else if (manual && run.data?.error?.code === "data_file_too_large") pill = { kind: "failed", label: "Data file too large" };
  else if (manual) pill = { kind: "failed", label: "Extraction failed" };
  if (results?.flags.length === 0) {
    const { document, claims, matches } = results;
    const none = noFlags(claims, matches, matches ? uncheckedOf(document, claims, matches, []).length : 0);
    pill = { kind: none.clear ? "ok" : "review", label: none.label };
  }
  // A poll that fails keeps the last state on screen: the next one may well succeed.
  if (run.isError && run.data && pill.kind === "busy") pill = { kind: "busy", label: "Reconnecting" };
  // The API answers 404 for a run it does not know and 422 for an address that is no run ID at all.
  const http = run.error instanceof ApiError ? run.error.problem.status : undefined;
  // The run, or a part its screen needs, that did not load. A missing part would otherwise read as "Checking" for good.
  const parts = reviewing ? [document, claims] : status === "completed" ? [document, claims, flags] : [];
  const unloaded = [run, ...parts].filter((q) => q.isError && !q.data);
  let view: { key: string; title: string; text: string; body: React.ReactNode };
  if (run.isError && !run.data && (http === 404 || http === 422)) {
    pill = { kind: "failed", label: "Not found" };
    view = {
      key: "missing",
      title: "This run does not exist",
      text: http === 404 ? run.error.message : "No run has this address. The link may be cut short or mistyped.",
      body: <Retry label="Check a report" />,
    };
  } else if (unloaded.length > 0) {
    // Anything else says nothing about the run itself, so the same address is worth another try.
    pill = { kind: "failed", label: "Load failed" };
    view = {
      key: "unloaded",
      title: "This run could not be loaded",
      text: unloaded[0].error?.message ?? "",
      body: (
        <Button size="lg" onClick={() => unloaded.forEach((q) => void q.refetch())}>
          Try again
        </Button>
      ),
    };
  } else if (reviewing && document.data && claims.data) {
    view = {
      key: "confirm",
      title: quota ? "Today's AI quota is used up" : manual ? "Enter the claims by hand" : "Check what was read",
      text: quota
        ? "LabLint reads reports with an AI model on a daily allowance that every visitor shares. Try again tomorrow, or open the example report to see a full result."
        : manual
          ? "The report was read, but its numbers could not be extracted. Add the values it states, then check them."
          : "Confirm the numbers LabLint found before the engine recomputes them.",
      body: (
        <>
          {quota && (
            <div className="mb-6 flex flex-wrap items-center gap-x-4 gap-y-3">
              <ExampleLink />
              <p className="text-sm text-muted-foreground">
                Or enter this report&apos;s numbers by hand below. Checking them needs no AI.
              </p>
            </div>
          )}
          {manual && !quota && (
            <div className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-3">
              <p role="alert" className="flex items-center gap-2 text-sm text-sev-warning">
                <CircleAlert aria-hidden className="size-4 shrink-0" />
                {run.data?.error?.message}
              </p>
              {/* The provider's own limit also ends here, so a full result stays one step away. */}
              <ExampleLink quiet />
            </div>
          )}
          <ConfirmScreen
            document={document.data}
            graph={claims.data.graph}
            rejected={claims.data.rejected}
            confirming={confirm.isPending}
            error={confirm.isError ? confirm.error.message : null}
            onConfirm={(g) => confirm.mutate(g)}
          />
        </>
      ),
    };
  } else if (status === "failed" && !manual) {
    view = {
      key: "failed",
      title: "The check failed",
      text: run.data?.error?.message ?? "Try again in a moment.",
      body: <Retry label="Upload again" />,
    };
  } else if (results) {
    view = {
      key: "results",
      title: "Results",
      text: results.flags.length
        ? "Select a flag to see the expected value, the calculation trace and why it was flagged."
        : "What LabLint recomputed from the numbers in this report.",
      body: <ResultsView {...results} />,
    };
  } else {
    view = {
      key: "progress",
      title: "Checking your report",
      text: "This page updates by itself. Reading can take a couple of minutes.",
      body: <Progress status={status} />,
    };
  }

  return (
    <div className="mx-auto w-full max-w-7xl px-4 pt-8 pb-24 sm:px-6 sm:pt-10">
      {/* The status pill stays mounted across every state, so it can morph and announce changes. */}
      {/* Two fixed columns from tablet up: a wrapping row let longer text push the pill, and the page, down. */}
      <div className="mb-8 grid items-start gap-x-6 gap-y-4 sm:grid-cols-[minmax(0,1fr)_auto]">
        <motion.div
          key={view.key}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: duration.fast }}
        >
          <h1 className="text-3xl sm:text-4xl">{view.title}</h1>
          <p className="mt-2 max-w-xl text-muted-foreground">{view.text}</p>
        </motion.div>
        <StatusPill state={pill} href={view.key === "results" ? "#flags-heading" : undefined} className="justify-self-start" />
      </div>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={view.key}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: duration.fast }}
        >
          {view.body}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

/** The example is served from fixtures shipped with the app: it needs neither the API nor a model. */
function ExampleLink({ quiet }: { quiet?: boolean }) {
  return (
    <Link
      href={`/runs/${EXAMPLE_RUN_ID}`}
      className={buttonVariants(quiet ? { size: "sm", variant: "outline" } : { size: "lg" })}
    >
      Open the example report
    </Link>
  );
}

function Retry({ label }: { label: string }) {
  return (
    <Link href="/check" className={buttonVariants({ size: "lg" })}>
      {label}
    </Link>
  );
}

/** Stepper plus a skeleton with the same two-panel dimensions as the next screen, so nothing jumps (CLS). */
function Progress({ status }: { status: RunStatus | undefined }) {
  const current = STEPS.findIndex((s) => s.status === status);
  return (
    <div>
      <ol aria-label="Progress" className="mb-8 flex flex-wrap gap-1.5">
        {STEPS.map((s, i) => {
          const done = current > i;
          const now = current === i;
          return (
            <li
              key={s.status}
              aria-current={now ? "step" : undefined}
              className={cn(
                "relative isolate flex h-9 items-center gap-2 rounded-full px-3.5 text-[0.8125rem]",
                now ? "font-medium text-foreground" : done ? "text-muted-foreground" : "text-faint",
              )}
            >
              {/* One highlight that springs along the steps as the run advances. */}
              {now && (
                <motion.span
                  layoutId="run-step"
                  transition={spring.snappy}
                  style={{ borderRadius: 999 }}
                  className="surface-raised absolute inset-0 -z-10"
                />
              )}
              {done ? <Check aria-hidden className="size-3.5 text-ok" /> : <span className="tabular text-xs">{i + 1}</span>}
              {s.label}
              {done && <span className="sr-only"> (done)</span>}
            </li>
          );
        })}
      </ol>
      <PanelsSkeleton />
    </div>
  );
}
