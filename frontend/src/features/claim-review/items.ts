import type { Claim, ClaimGraph, DocElement, DocumentModel, Formula, Quantity, Statement } from "@/lib/api/types";
import { formatNumber, formatUnit } from "@/features/flags/format";

export type ItemKind = "quantities" | "formulas" | "claims" | "statements";
export type Item =
  | { kind: "quantities"; index: number; data: Quantity }
  | { kind: "formulas"; index: number; data: Formula }
  | { kind: "claims"; index: number; data: Claim }
  | { kind: "statements"; index: number; data: Statement };

export const KIND_LABEL: Record<ItemKind, string> = {
  quantities: "Quantities",
  formulas: "Formulas",
  claims: "Claims",
  statements: "Statements",
};
export const KINDS: ItemKind[] = ["quantities", "formulas", "claims", "statements"];

/** The report states a result that can be compared with its data. */
export const hasResults = (graph: ClaimGraph) => graph.claims.length + (graph.recomputations?.length ?? 0) > 0;

export function itemsOf(graph: ClaimGraph, kind: ItemKind): Item[] {
  return (graph[kind] as Item["data"][]).map((data, index) => ({ kind, index, data }) as Item);
}

const pm = (v?: number | null, u?: number | null, unit?: string | null) =>
  `${v == null ? "?" : formatNumber(v)}${u != null ? ` ± ${formatNumber(u)}` : ""}${unit ? ` ${formatUnit(unit)}` : ""}`;

export function summary(item: Item): string {
  switch (item.kind) {
    case "quantities": {
      const q = item.data;
      if (q.kind === "data_column") return `${q.name}: ${q.values?.length ?? 0} values${q.unit ? ` in ${formatUnit(q.unit)}` : ""}`;
      // The report's formula gives it. "g = ?" would read as a number that was not found.
      if (q.kind === "derived" && q.value == null) return `${q.name}: calculated${q.unit ? `, in ${formatUnit(q.unit)}` : ""}`;
      return `${q.name} = ${pm(q.value, q.uncertainty, q.unit)}`;
    }
    case "formulas":
      return `${item.data.target} = ${item.data.expr}`;
    case "claims": {
      const c = item.data;
      return `${c.quantity} (${c.stat}) = ${pm(c.value, c.uncertainty, c.unit)}`;
    }
    case "statements":
      return [item.data.quantity, item.data.kind.replaceAll("_", " "), item.data.reference].filter(Boolean).join(" ");
  }
}

export function withItem(graph: ClaimGraph, item: Item): ClaimGraph {
  const list = [...graph[item.kind]] as Item["data"][];
  list[item.index] = item.data;
  return { ...graph, [item.kind]: list };
}

/** Without `item`, found by identity: its position may have changed since it was read from the list. */
export function withoutItem(graph: ClaimGraph, item: Item): ClaimGraph {
  return { ...graph, [item.kind]: (graph[item.kind] as Item["data"][]).filter((data) => data !== item.data) };
}

/** Puts a removed item back at the position it had (undo). */
export function withRestored(graph: ClaimGraph, item: Item): ClaimGraph {
  const list = [...graph[item.kind]] as Item["data"][];
  list.splice(Math.min(item.index, list.length), 0, item.data);
  return { ...graph, [item.kind]: list };
}

/** Text of an anchorable element or table cell, used as `source_text` of manual items. */
export function anchorText(doc: DocumentModel, id: string): string {
  for (const el of doc.elements) {
    if (el.id === id) return el.type === "table" ? el.rows[0]?.map((c) => c.text).join(" | ") ?? "" : el.text;
    if (el.type === "table") {
      for (const row of el.rows) for (const cell of row) if (cell.id === id) return cell.text;
    }
  }
  return "";
}

export function anchorOptions(doc: DocumentModel, current: string): { id: string; text: string }[] {
  // shortcut: one option per table cell, so a long data file makes a long list; group them per table if that gets in the way.
  const options = doc.elements.flatMap((el: DocElement) => [
    { id: el.id, text: anchorText(doc, el.id) },
    ...(el.type === "table"
      ? el.rows.flatMap((row, r) =>
          row.map((cell, c) => ({ id: cell.id, text: `Table · ${el.rows[0][c]?.text ?? ""}${r > 0 ? ` — ${cell.text}` : ""}` })),
        )
      : []),
  ]);
  // A select whose value has no option shows the first one instead, as if the item were found there.
  return options.some((o) => o.id === current) ? options : [{ id: current, text: anchorText(doc, current) }, ...options];
}

export function blankItem(kind: ItemKind, anchorId: string, sourceText: string): Item["data"] {
  const anchor = { anchor_id: anchorId, source_text: sourceText };
  switch (kind) {
    case "quantities":
      return { name: "", kind: "constant", unit: null, value: null, uncertainty: null, ...anchor };
    case "formulas":
      return { target: "", expr: "", ...anchor };
    case "claims":
      return { quantity: "", stat: "value", value: 0, uncertainty: null, unit: null, decimals: 0, ...anchor };
    case "statements":
      return { kind: "agrees", quantity: "", reference: "", ...anchor };
  }
}

/** Parses a number as students write it, with a decimal comma or point. */
export function parseNumber(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : Number.NaN;
}

/** Digits after the decimal separator, which the engine's rounding checks need (contracts 2). */
export function decimalsOf(text: string): number {
  const t = text.trim().replace(",", ".");
  const dot = t.indexOf(".");
  return dot < 0 ? 0 : t.length - dot - 1;
}

/**
 * A claim's value with the decimals the report wrote: 9.3 with 2 decimals reads 9.30. As stored when
 * those decimals cannot print it: 6 × 10^-3 has none, and 0.006 written with none would read 0.
 */
export function writtenValue(value: number, decimals: number): string {
  const text = value.toFixed(decimals);
  return Number(text) === value ? text : String(value);
}
