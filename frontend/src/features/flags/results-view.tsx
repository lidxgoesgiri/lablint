"use client";

import { useMemo, useState } from "react";
import type { DocumentModel, Flag } from "@/lib/api/types";
import { ReportViewer, showAnchor, type Mark } from "@/features/report-viewer/report-viewer";
import { CHECKS, SEVERITIES, SEVERITY_LABEL, countBySeverity } from "./format";
import { FlagList } from "./flag-list";
import { SEVERITY_ICON, SEVERITY_TEXT } from "./severity";
import { cn } from "@/lib/utils";

const RANK = { error: 0, warning: 1, info: 2 } as const;

/** Results page body (PRD 8.1 step 6): summary, report with severity highlights, flag panel. */
export function ResultsView({ document, flags }: { document: DocumentModel; flags: Flag[] }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const counts = countBySeverity(flags);
  const selected = flags.find((f) => f.id === selectedId) ?? null;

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
    <div className="space-y-4">
      <section aria-label="Summary" className="flex flex-wrap gap-3">
        {SEVERITIES.map((s) => {
          const Icon = SEVERITY_ICON[s];
          return (
            <div key={s} className="flex min-w-32 items-center gap-3 rounded-xl border border-border bg-card px-4 py-3">
              <Icon aria-hidden className={cn("size-5", SEVERITY_TEXT[s])} />
              <div>
                <div className="tabular text-2xl leading-none">{counts[s]}</div>
                <div className="text-xs text-muted-foreground">{SEVERITY_LABEL[s]}{counts[s] === 1 ? "" : "s"}</div>
              </div>
            </div>
          );
        })}
      </section>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,28rem)]">
        <section aria-labelledby="report-heading" className="min-w-0 rounded-xl border border-border bg-card p-4">
          <h2 id="report-heading" className="mb-3 text-sm font-medium">
            Report <span className="text-muted-foreground">· {document.source.filename}</span>
          </h2>
          <ReportViewer document={document} marks={marks} selectedId={selected?.anchor.id ?? null} onSelect={selectFromReport} />
        </section>
        <section aria-labelledby="flags-heading" className="min-w-0">
          <h2 id="flags-heading" className="mb-3 text-sm font-medium">
            Flags
          </h2>
          {flags.length === 0 ? (
            <p className="rounded-xl border border-border bg-card p-4 text-sm">
              Every claim LabLint could recompute matches what you wrote.
            </p>
          ) : (
            <FlagList
              flags={flags}
              selectedId={selectedId}
              onSelect={(id) => setSelectedId((cur) => (cur === id ? null : id))}
              onShowInReport={(f) => {
                setSelectedId(f.id);
                showAnchor(f.anchor.id);
              }}
            />
          )}
        </section>
      </div>
    </div>
  );
}
