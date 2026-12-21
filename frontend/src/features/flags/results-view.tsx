"use client";

import { CircleAlert, CircleCheck } from "lucide-react";
import { useMemo, useState } from "react";
import type { Claims, DocumentModel, Flag } from "@/lib/api/types";
import { hasResults } from "@/features/claim-review/items";
import { LeftOut } from "@/features/claim-review/left-out";
import { ReportPanel, showAnchor, type Mark } from "@/features/report-viewer/report-viewer";
import { feedbackOf } from "./feedback-export";
import { FeedbackActions, PrintableFeedback, usePrinting } from "./feedback-report";
import { CHECKS, SEVERITY_LABEL } from "./format";
import { FlagList } from "./flag-list";

const RANK = { error: 0, warning: 1, info: 2 } as const;

/** Results page body (PRD 8.1 step 6): the report with severity highlights beside the flag panel. */
export function ResultsView({
  document,
  flags,
  claims,
}: {
  document: DocumentModel;
  flags: Flag[];
  /** The claims that were checked, with what the API's validators kept out of them. */
  claims?: Claims;
}) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = flags.find((f) => f.id === selectedId) ?? null;
  const feedback = useMemo(() => feedbackOf(document.source.filename, flags, claims), [document, flags, claims]);
  const printing = usePrinting();

  const marks = useMemo(() => {
    const m: Record<string, Mark> = {};
    for (const f of flags) {
      const prev = m[f.anchor.id];
      // The most severe flag decides the highlight; the label lists all of them.
      const label = `${SEVERITY_LABEL[f.severity]} ${f.check} ${CHECKS[f.check] ?? ""}`.trim();
      if (!prev || RANK[f.severity] < RANK[prev.severity ?? "info"]) {
        m[f.anchor.id] = { severity: f.severity, label: prev ? `${label}; ${prev.label}` : label };
      } else {
        m[f.anchor.id] = { ...prev, label: `${prev.label}; ${label}` };
      }
    }
    return m;
  }, [flags]);

  const selectFromReport = (anchorId: string) => {
    const matches = flags.filter((f) => f.anchor.id === anchorId);
    const i = matches.findIndex((f) => f.id === selectedId);
    const next = matches[(i + 1) % matches.length];
    if (!next) return;
    setSelectedId(next.id);
    const card = window.document.querySelector<HTMLButtonElement>(`[aria-controls="flag-${next.id}-detail"]`);
    card?.scrollIntoView({ block: "nearest" });
    card?.focus({ preventScroll: true });
  };

  return (
    <>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,28rem)]">
        <ReportPanel
          document={document}
          marks={marks}
          selectedId={selected?.anchor.id ?? null}
          onSelect={selectFromReport}
          hint={flags.length ? "Select a highlight to open its flag." : undefined}
        />
        <section aria-labelledby="flags-heading" className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-1 pt-3 pb-4">
            <h2 id="flags-heading" className="text-lg">
              Flags
            </h2>
            <FeedbackActions feedback={feedback} filename={document.source.filename} />
          </div>
          {flags.length === 0 ? (
            <p className="surface flex items-start gap-3 rounded-3xl p-6 leading-relaxed">
              {/* No flag is not a pass while items were left out: the engine may have had nothing to recompute. */}
              {claims && !claims.rejected.length && !hasResults(claims.graph) ? (
                <>
                  <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-sev-warning" />
                  LabLint found no result to check in this report. It recomputes values, statistics, fits and percent errors
                  that the report states next to its data.
                </>
              ) : claims?.rejected.length ? (
                <>
                  <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-sev-warning" />
                  Nothing was flagged in what LabLint could read. Part of the report was not read safely, so this is not an
                  all-clear. See the list below.
                </>
              ) : (
                <>
                  <CircleCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-ok" />
                  Every claim LabLint could recompute matches what you wrote.
                </>
              )}
            </p>
          ) : (
            <FlagList
              flags={flags}
              graph={claims?.graph}
              selectedId={selectedId}
              onSelect={(id) => setSelectedId((cur) => (cur === id ? null : id))}
              onShowInReport={(f) => {
                setSelectedId(f.id);
                showAnchor(f.anchor.id);
              }}
            />
          )}
          {claims && claims.rejected.length > 0 && (
            <div className="mt-4">
              <LeftOut items={claims.rejected} graph={claims.graph} done />
            </div>
          )}
        </section>
      </div>
      {printing && <PrintableFeedback feedback={feedback} />}
    </>
  );
}
