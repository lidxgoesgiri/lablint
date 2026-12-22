"use client";

import { CircleAlert, CircleCheck } from "lucide-react";
import { useMemo, useState } from "react";
import type { Claims, DocumentModel, Flag, Match } from "@/lib/api/types";
import { LeftOut } from "@/features/claim-review/left-out";
import { ReportPanel, showAnchor, type Mark } from "@/features/report-viewer/report-viewer";
import { feedbackOf } from "./feedback-export";
import { FeedbackActions, PrintableFeedback, usePrinting } from "./feedback-report";
import { CHECKS, SEVERITY_LABEL } from "./format";
import { FlagList } from "./flag-list";
import { MatchList, UncheckedList } from "./match-list";
import { type Place, placeOf } from "./matches";
import { noFlags } from "./no-flags";
import { uncheckedOf } from "./unchecked";

const RANK = { error: 0, warning: 1, info: 2 } as const;

/** Results page body (PRD 8.1 step 6): the report with severity highlights beside the flag panel. */
export function ResultsView({
  document,
  flags,
  claims,
  matches,
}: {
  document: DocumentModel;
  flags: Flag[];
  /** The claims that were checked, with what the API's validators kept out of them. */
  claims: Claims;
  /** The results that came out as stated. Null when the API has no list of them. */
  matches: Match[] | null;
}) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = flags.find((f) => f.id === selectedId) ?? null;
  const unchecked = useMemo(() => matches && uncheckedOf(document, claims, matches, flags), [document, claims, matches, flags]);
  const feedback = useMemo(
    () => feedbackOf(document.source.filename, flags, claims, matches, unchecked),
    [document, flags, claims, matches, unchecked],
  );
  const printing = usePrinting();
  const none = noFlags(claims, matches, unchecked?.length);

  const ticks = useMemo(() => {
    const t: Record<string, Place[]> = {};
    for (const m of matches ?? []) {
      const place = m.exact ? placeOf(document, m) : null;
      // Two readings may confirm the same number.
      if (place && !t[place.id]?.some((p) => p.start === place.start)) (t[place.id] ??= []).push(place);
    }
    return t;
  }, [document, matches]);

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
          ticks={ticks}
          selectedId={selected?.anchor.id ?? null}
          onSelect={selectFromReport}
          hint={[
            flags.length > 0 && "Select a highlight to open its flag.",
            Object.keys(ticks).length > 0 && "A tick marks a result that came out the same when LabLint recomputed it.",
          ]
            .filter(Boolean)
            .join(" ")}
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
              {none.clear ? (
                <CircleCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-ok" />
              ) : (
                <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-sev-warning" />
              )}
              {none.text}
            </p>
          ) : (
            <FlagList
              flags={flags}
              graph={claims.graph}
              selectedId={selectedId}
              onSelect={(id) => setSelectedId((cur) => (cur === id ? null : id))}
              onShowInReport={(f) => {
                setSelectedId(f.id);
                showAnchor(f.anchor.id);
              }}
            />
          )}
          {!unchecked && claims.rejected.length > 0 && (
            <div className="mt-4">
              <LeftOut items={claims.rejected} graph={claims.graph} done />
            </div>
          )}
          {unchecked && unchecked.length > 0 && (
            <div className="mt-4">
              <UncheckedList items={unchecked} flagged={flags.length > 0} onShow={showAnchor} />
            </div>
          )}
          {matches && matches.length > 0 && (
            <div className="mt-4">
              <MatchList document={document} matches={matches} flagged={flags.length > 0} onShow={showAnchor} />
            </div>
          )}
        </section>
      </div>
      {printing && <PrintableFeedback feedback={feedback} />}
    </>
  );
}
