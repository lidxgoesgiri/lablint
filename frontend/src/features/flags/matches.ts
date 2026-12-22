import type { DocumentModel, Match } from "@/lib/api/types";
import { writtenValue } from "@/features/claim-review/items";

const STAT: Record<string, string> = {
  mean: "mean",
  sd: "SD",
  se: "SE",
  n: "n",
  slope: "slope",
  intercept: "intercept",
  r2: "r²",
  percent_error: "percent error",
};

/** "T (mean)". A plain value goes by its name, and so does a recomputed result, which says there what it is. */
export function nameOf({ quantity, stat }: Pick<Match, "quantity" | "stat">): string {
  const what = STAT[stat ?? ""];
  return what && what !== quantity.toLowerCase() ? `${quantity} (${what})` : quantity;
}

/** A stretch of the text of a paragraph or a table cell. */
export type Place = { id: string; start: number; end: number };

/** The number as reports write it: decimals behind a comma or a point, thousands set apart or not. */
export function written(m: Pick<Match, "value" | "decimals">): RegExp {
  // What stands before it is matched and not looked behind at: Safari before 16.4 has no lookbehind.
  const [whole, decimals] = writtenValue(Math.abs(m.value), m.decimals).split(".");
  const digits = whole.replace(/\B(?=(\d{3})+$)/g, "[.,\\s]?");
  return new RegExp(`(^|[^\\d.,])${digits}${decimals ? `[.,]${decimals}` : ""}(?![.,]?\\d)`, "g");
}

/**
 * Where the report states a result. Null unless its number stands exactly once at the anchor: a
 * tick on the other one would vouch for a number that nobody checked.
 */
export function placeOf(document: DocumentModel, m: Pick<Match, "stat" | "value" | "decimals" | "anchor">): Place | null {
  const number = written(m);
  const places = document.elements.flatMap((el) => {
    // Taken from a table as a whole, the number of readings is the label of its last row.
    if (m.stat === "n" && el.type === "table" && el.id === m.anchor.id) return [];
    const texts = el.type === "table" ? el.rows.flat().filter((c) => [el.id, c.id].includes(m.anchor.id)) : el.id === m.anchor.id ? [el] : [];
    return texts.flatMap(({ id, text }) =>
      [...text.matchAll(number)].map(({ index, 0: hit, 1: before }) => ({ id, start: index + before.length, end: index + hit.length })),
    );
  });
  return places.length === 1 ? places[0] : null;
}

/** Gives the position of an anchor in the report, with an unknown one after all others. */
export function orderOf(document: DocumentModel) {
  const ids = document.elements.flatMap((el) => [el.id, ...(el.type === "table" ? el.rows.flat().map((c) => c.id) : [])]);
  const order = new Map(ids.map((id, i) => [id, i]));
  return (anchorId: string | null) => order.get(anchorId ?? "") ?? ids.length;
}

/** The results in the order of the report. Cells of one table that share a name, as "Mass, row 1" and "Mass, row 2", are one group. */
export function groupsOf(document: DocumentModel, matches: Match[]): { name: string; matches: Match[] }[] {
  const at = orderOf(document);
  const groups = new Map<string, { name: string; matches: Match[] }>();
  [...matches]
    .sort((a, b) => at(a.anchor.id) - at(b.anchor.id))
    .forEach((m, i) => {
      const [table, cell] = m.anchor.id.split(":r");
      const cut = cell ? m.quantity.lastIndexOf(", ") : -1;
      const name = m.quantity.slice(0, Math.max(cut, 0));
      const key = name ? `${table} ${name}` : String(i);
      const group = groups.get(key);
      if (group) {
        group.name = name;
        group.matches.push(m);
      } else {
        groups.set(key, { name: nameOf(m), matches: [m] });
      }
    });
  return [...groups.values()];
}
