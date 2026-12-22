"use client";

import { ChevronDown, CircleCheck, CircleDashed } from "lucide-react";
import { type ReactNode, useState } from "react";
import type { DocumentModel, Match } from "@/lib/api/types";
import { writtenValue } from "@/features/claim-review/items";
import { cn } from "@/lib/utils";
import { formatNumber, formatUnit } from "./format";
import { groupsOf, placeOf } from "./matches";
import type { Unchecked } from "./unchecked";

type ListProps = {
  /** Flags stand above it. They come first, so the list starts closed. */
  flagged: boolean;
  /** Gets the anchor in the report where the result stands. */
  onShow: (anchorId: string) => void;
};

function Card({ icon, title, flagged, children }: { icon: ReactNode; title: string; flagged: boolean; children: ReactNode }) {
  return (
    <details open={!flagged} className="surface group/card rounded-3xl p-2">
      <summary className="hover-wash flex cursor-pointer list-none items-center gap-2.5 rounded-2xl px-3 py-2.5 text-[0.9375rem] font-medium [&::-webkit-details-marker]:hidden">
        {icon}
        <span className="min-w-0 flex-1">{title}</span>
        <Chevron className="group-open/card:rotate-180" />
      </summary>
      {children}
    </details>
  );
}

/** What is left for the reader: no flag on a number means little when nobody checked it. */
export function UncheckedList({ items, flagged, onShow }: ListProps & { items: Unchecked[] }) {
  return (
    <Card
      icon={<CircleDashed aria-hidden className="size-4 shrink-0 text-sev-warning" />}
      title={`${items.length} ${items.length === 1 ? "result" : "results"} not checked`}
      flagged={flagged}
    >
      <p className="px-3 pt-0.5 pb-2 text-sm leading-relaxed text-muted-foreground">
        LabLint found these in the report but had no safe way to recompute them. Check them by hand.
      </p>
      <ul translate="no" className="text-sm leading-relaxed">
        {items.map(({ text, anchorId }) => (
          <li key={text} className="border-t border-border px-1 py-0.5">
            {anchorId ? (
              <button
                type="button"
                title="Show in report"
                onClick={() => onShow(anchorId)}
                className="hover-wash w-full rounded-lg px-2 py-1.5 text-left break-words"
              >
                {text}
              </button>
            ) : (
              <p className="px-2 py-1.5 break-words">{text}</p>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** What was recomputed and is right: two flags alone do not say that forty other numbers were checked. */
export function MatchList({ document, matches, flagged, onShow }: ListProps & { document: DocumentModel; matches: Match[] }) {
  const show = (m: Match) => onShow(placeOf(document, m)?.id ?? m.anchor.id);
  return (
    <Card
      icon={<CircleCheck aria-hidden className="size-4 shrink-0 text-ok" />}
      title={`${matches.length} ${flagged ? "other " : ""}${matches.length === 1 ? "result matches" : "results match"}`}
      flagged={flagged}
    >
      <table className="mt-1 w-full text-sm">
        <thead>
          <tr className="text-xs text-faint">
            <th scope="col" className="px-3 py-1.5 text-left font-normal">
              Result
            </th>
            <th scope="col" className="px-2 py-1.5 text-right font-normal">
              Report
            </th>
            <th scope="col" className="px-3 py-1.5 text-right font-normal">
              Recomputed
            </th>
          </tr>
        </thead>
        {groupsOf(document, matches).map((group, i) => (
          <Group key={i} {...group} onShow={show} />
        ))}
      </table>
      {matches.some((m) => !m.exact) && (
        <p className="px-3 pt-2 pb-1.5 text-xs leading-relaxed text-muted-foreground">
          ≈ differs in the last digits, which rounding on the way explains.
        </p>
      )}
    </Card>
  );
}

function Chevron({ className }: { className?: string }) {
  return <ChevronDown aria-hidden className={cn("size-4 shrink-0 text-faint transition-transform duration-(--dur-fast)", className)} />;
}

function Group({ name, matches, onShow }: { name: string; matches: Match[]; onShow: (m: Match) => void }) {
  const [open, setOpen] = useState(false);
  if (matches.length === 1) {
    return (
      <tbody>
        <Row name={name} match={matches[0]} onShow={onShow} />
      </tbody>
    );
  }
  return (
    <tbody>
      <tr className="border-t border-border">
        <td colSpan={3} className="p-0">
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
            className="hover-wash flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left"
          >
            <span translate="no" className="min-w-0 flex-1 break-words">
              {name} <span className="text-muted-foreground">{matches.length} cells</span>
            </span>
            <Chevron className={open ? "rotate-180" : undefined} />
          </button>
        </td>
      </tr>
      {open && matches.map((m) => <Row key={m.anchor.id} name={m.quantity.slice(name.length + 2)} match={m} onShow={onShow} inGroup />)}
    </tbody>
  );
}

function Row({ name, match, onShow, inGroup }: { name: string; match: Match; onShow: (m: Match) => void; inGroup?: boolean }) {
  const unit = match.unit ?? (match.stat === "percent_error" ? "%" : null);
  const power = formatNumber(match.value);
  return (
    <tr translate="no" className="border-t border-border align-top">
      <td className={cn("py-0.5", inGroup ? "pl-5" : "pl-1")}>
        <button
          type="button"
          title="Show in report"
          onClick={() => onShow(match)}
          className="hover-wash rounded-lg px-2 py-1.5 text-left wrap-anywhere"
        >
          {name}
        </button>
      </td>
      {/* On a phone a value may take two lines: kept on one, it pushes the last column off the screen. */}
      <td className="tabular px-2 py-2 text-right sm:whitespace-nowrap">
        {/* With the decimals of the report, unless they take a row of zeros to write. */}
        {power.includes("×") ? power : writtenValue(match.value, match.decimals)}
        {unit && ` ${formatUnit(unit)}`}
      </td>
      <td className="tabular px-3 py-2 text-right sm:whitespace-nowrap text-muted-foreground">
        {match.exact ? "" : "≈ "}
        {formatNumber(match.computed)}
      </td>
    </tr>
  );
}
