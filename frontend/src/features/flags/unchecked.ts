import type { Claim, Claims, DocumentModel, Flag, Match, RejectedItem } from "@/lib/api/types";
import { anchorText } from "@/features/claim-review/items";
import { nameOf, orderOf, placeOf, written } from "./matches";

/** A part of the report that nothing checked, in its own words. `anchorId` is null when its place is not known. */
export type Unchecked = { text: string; anchorId: string | null };

type Stated = Pick<Claim, "quantity" | "stat" | "value" | "decimals" | "anchor_id" | "source_text">;

/** The digits of a number without its power of ten: 78.9 GPa and 78900 MPa are one result. */
const digits = (x: number, count?: number) => Math.abs(x).toExponential(count).split("e")[0];

/** `x` is `y` written again, as it was or rounded. One or two digits are too few to tell a rounding from another number. */
function isCopy(x: number, y: number): boolean {
  const d = digits(x);
  return digits(y, d.length > 3 ? d.length - 2 : undefined) === d;
}

/** The result an item of the validators states, if it states one. */
function statedIn({ kind, item }: RejectedItem): Stated | null {
  if (kind === "claim") return item as Stated;
  if (kind !== "quantity" || item.kind !== "derived" || item.value == null) return null;
  return { ...(item as Stated), quantity: item.name as string, stat: "value", decimals: 0 };
}

/**
 * What the report states and nothing recomputed, in the order of the report. An input or a formula
 * that could not be read is not listed itself: it shows in the results that need it.
 */
export function uncheckedOf(document: DocumentModel, claims: Claims, matches: Match[], flags: Flag[]): Unchecked[] {
  const checked = [...matches.map((m) => m.value), ...flags.flatMap((f) => f.reported?.value ?? [])];
  const columns = new Map(claims.graph.quantities.map((q) => [q.name, q.values]));
  const seen = new Set<string>();
  const list: Unchecked[] = [];

  const add = (words: string, anchorId: string | null, name = "") => {
    if (!seen.has(words)) list.push({ text: name + words, anchorId });
    seen.add(words);
  };
  const addResult = (s: Stated, placed: boolean) => {
    const isData = s.stat === "n" || (s.stat === "value" && columns.get(s.quantity)?.includes(s.value));
    if (isData || seen.has(digits(s.value)) || checked.some((v) => isCopy(s.value, v))) return;
    const place = placeOf(document, { ...s, anchor: { id: s.anchor_id } });
    // Quoted by the header of its row, with the number in a cell further on.
    const cell = place && !written(s).test(s.source_text) ? `: ${anchorText(document, place.id).slice(place.start, place.end)}` : "";
    seen.add(digits(s.value));
    // A bare number does not say what it is.
    const name = /\p{L}{3}|=/u.test(s.source_text) ? "" : `${nameOf(s)}: `;
    add(s.source_text + cell, placed ? (place?.id ?? s.anchor_id) : null, name);
  };

  for (const claim of claims.graph.claims) addResult(claim, true);
  for (const r of claims.rejected) {
    const stated = statedIn(r);
    const placed = r.reason !== "anchor";
    const { source_text: words, anchor_id: id } = r.item as Stated;
    if (stated) addResult(stated, placed);
    else if (r.kind === "statement") add(words, placed ? id : null);
    // Named after its first cell, "Mass, row 1", it stands for the whole line.
    else if (r.reason === "misfit") add(`${words.replace(/, [^,]*$/, "")} (table)`, id);
  }
  const at = orderOf(document);
  return list.sort((a, b) => at(a.anchorId) - at(b.anchorId));
}
