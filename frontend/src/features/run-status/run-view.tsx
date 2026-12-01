"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { buttonVariants } from "@/components/ui/button";
import { runsApi } from "@/lib/api/runs";
import type { ClaimGraph, RunStatus } from "@/lib/api/types";
import { ConfirmScreen } from "@/features/claim-review/confirm-screen";
import { ResultsView } from "@/features/flags/results-view";
import { duration } from "@/lib/motion-tokens";
import { StatusPill } from "./status-pill";
import { pillFor, useRun } from "./use-run";

const STEPS: { status: RunStatus; label: string }[] = [
  { status: "uploaded", label: "Upload" },
  { status: "ingesting", label: "Read the document" },
  { status: "extracting", label: "Read the structure (AI)" },
  { status: "awaiting_confirmation", label: "You confirm" },
  { status: "computing", label: "Recompute (engine)" },
  { status: "completed", label: "Results" },
];

/** One run, from status polling through confirmation to results. */
export function RunView() {
  const { id } = useParams<{ id: string }>();
  const run = useRun(id);
  const status = run.data?.status;
  const ready = status === "awaiting_confirmation" || status === "completed";

  const document = useQuery({
    queryKey: ["run", id, "document"],
    queryFn: () => runsApi.getDocument(id),
    enabled: ready,
    staleTime: Infinity,
  });
  const claims = useQuery({
    queryKey: ["run", id, "claims"],
    queryFn: () => runsApi.getClaims(id),
    enabled: status === "awaiting_confirmation",
  });
  const flags = useQuery({
    queryKey: ["run", id, "flags"],
    queryFn: () => runsApi.getFlags(id),
    enabled: status === "completed",
  });

  const client = useQueryClient();
  const confirm = useMutation({
    mutationFn: async (graph: ClaimGraph) => {
      await runsApi.saveClaims(id, graph);
      return runsApi.confirm(id);
    },
    onSuccess: (next) => client.setQueryData(["run", id], next),
  });

  if (run.isError) {
    return (
      <Shell pill={<StatusPill state={{ kind: "failed", label: "Not found" }} />}>
        <div className="rounded-xl border border-border bg-card p-6">
          <h1 className="text-lg font-medium">This run could not be loaded</h1>
          <p className="mt-1 text-sm text-muted-foreground">{run.error.message}</p>
          <Link href="/check" className={buttonVariants({ className: "mt-4" })}>
            Check a report
          </Link>
        </div>
      </Shell>
    );
  }

  const pill = pillFor(status, flags.data?.length);
  let body: React.ReactNode;
  if (status === "failed") {
    body = (
      <div className="rounded-xl border border-border bg-card p-6">
        <h1 className="text-lg font-medium">{run.data?.error?.title ?? "The check failed"}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{run.data?.error?.detail ?? "Try again in a moment."}</p>
        <Link href="/check" className={buttonVariants({ className: "mt-4" })}>
          Upload again
        </Link>
      </div>
    );
  } else if (status === "awaiting_confirmation" && document.data && claims.data) {
    body = (
      <>
        <Heading title="Check what was read" text="Confirm the numbers LabLint found before the engine recomputes them." />
        <ConfirmScreen document={document.data} graph={claims.data} confirming={confirm.isPending} onConfirm={(g) => confirm.mutate(g)} />
        {confirm.isError && (
          <p role="alert" className="mt-3 text-sm text-sev-error">
            {confirm.error.message}
          </p>
        )}
      </>
    );
  } else if (status === "completed" && document.data && flags.data) {
    body = (
      <>
        <Heading title="Results" text="Select a flag to see the expected value, the calculation trace and why it was flagged." />
        <ResultsView document={document.data} flags={flags.data} />
      </>
    );
  } else {
    body = <Progress status={status} />;
  }

  return (
    <Shell pill={<StatusPill state={pill} />}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={status === "awaiting_confirmation" || status === "completed" || status === "failed" ? status : "progress"}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: duration.fast }}
        >
          {body}
        </motion.div>
      </AnimatePresence>
    </Shell>
  );
}

function Shell({ pill, children }: { pill: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-6">
      <div className="mb-6 flex items-center justify-between gap-4">
        <p className="text-xs text-muted-foreground">Check run</p>
        {pill}
      </div>
      {children}
    </div>
  );
}

function Heading({ title, text }: { title: string; text: string }) {
  return (
    <div className="mb-4">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      <p className="text-sm text-muted-foreground">{text}</p>
    </div>
  );
}

/** Skeleton with the same two-panel dimensions as the next screen, so nothing jumps (CLS). */
function Progress({ status }: { status: RunStatus | undefined }) {
  const current = STEPS.findIndex((s) => s.status === status);
  return (
    <div>
      <Heading title="Checking your report" text="This page updates by itself. Reading usually takes under a minute." />
      <ol aria-label="Progress" className="mb-6 flex flex-wrap gap-x-6 gap-y-2 text-sm">
        {STEPS.map((s, i) => (
          <li
            key={s.status}
            aria-current={i === current ? "step" : undefined}
            className={i < current ? "text-foreground" : i === current ? "text-primary" : "text-muted-foreground"}
          >
            <span className="tabular mr-1.5 text-xs">{i + 1}</span>
            {s.label}
            {i < current && <span className="sr-only"> (done)</span>}
          </li>
        ))}
      </ol>
      <div aria-hidden className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
        <div className="space-y-2 rounded-xl border border-border bg-card p-4">
          {Array.from({ length: 12 }, (_, i) => (
            <div key={i} className="skeleton h-4 rounded" style={{ width: `${60 + ((i * 37) % 40)}%` }} />
          ))}
        </div>
        <div className="space-y-2">
          {Array.from({ length: 5 }, (_, i) => (
            <div key={i} className="skeleton h-16 rounded-lg" />
          ))}
        </div>
      </div>
    </div>
  );
}
