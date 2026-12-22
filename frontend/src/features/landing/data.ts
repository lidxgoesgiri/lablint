// Everything the landing page shows comes from engine output on the synthetic showcase reports
// (backend/scripts/export_demo_fixtures.py). Nothing here is typed by hand.
import type { ClaimGraph, DocumentModel, Flag, Match } from "@/lib/api/types";
import bandulJson from "./fixtures/demo-bandul.json";
import ohmJson from "./fixtures/demo-ohm.json";

type Fixture = { id: string; document: DocumentModel; graph: ClaimGraph; flags: Flag[]; matches: Match[] };

export const bandul = bandulJson as unknown as Fixture;
export const ohm = ohmJson as unknown as Fixture;
export const showcaseFilename = "demo-pendulum.docx";
export const allFlags: Flag[] = [...bandul.flags, ...ohm.flags];

const byCheck = (fx: Fixture, check: string) => {
  const flag = fx.flags.find((f) => f.check === check);
  if (!flag) throw new Error(`Fixture ${fx.id} has no ${check} flag`);
  return flag;
};

/** The uncertainty of g with fingerprint M-01: the hero's "Inspect a flag" and the trace card. */
export const showcaseFlag = byCheck(bandul, "B-01");

export type Line = { id: string; text: string; kind: "claim" | "formula" | "statement" | "quantity"; flag?: Flag };

function textOf(doc: DocumentModel, id: string): string {
  const el = doc.elements.find((e) => e.id === id);
  if (!el) return "";
  return el.type === "table" ? el.rows[0].map((c) => c.text).join(" | ") : el.text;
}

/** Report lines that carry a claim, formula or statement, in document order. */
export function anchoredLines(fx: Fixture): Line[] {
  const kinds = new Map<string, Line["kind"]>();
  fx.graph.claims.forEach((c) => kinds.set(c.anchor_id, "claim"));
  fx.graph.formulas.forEach((f) => kinds.set(f.anchor_id, "formula"));
  fx.graph.statements.forEach((s) => kinds.set(s.anchor_id, "statement"));
  return fx.document.elements
    .filter((el) => kinds.has(el.id) && el.type !== "table")
    .map((el) => ({
      id: el.id,
      text: textOf(fx.document, el.id),
      kind: kinds.get(el.id)!,
      flag: fx.flags.find((f) => f.anchor.id === el.id),
    }));
}

export const bandulLines = anchoredLines(bandul);

/** Counts for the workflow summary badge. */
export const bandulStats = {
  claims: bandul.graph.claims.length,
  items:
    bandul.graph.quantities.length +
    bandul.graph.formulas.length +
    bandul.graph.claims.length +
    bandul.graph.statements.length,
  flags: bandul.flags.length,
  flaggedClaims: bandul.graph.claims.filter((c) => bandul.flags.some((f) => f.anchor.id === c.anchor_id)).length,
};

/** Splits text into plain parts and the numbers a scan would read ("0,0097", "9,35"). */
export function splitNumbers(text: string): { text: string; number: boolean }[] {
  return text
    .split(/(-?\d+(?:[.,]\d+)?)/)
    .filter(Boolean)
    .map((part) => ({ text: part, number: /^-?\d/.test(part) }));
}
