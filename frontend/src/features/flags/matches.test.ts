import { describe, expect, it } from "vitest";
import type { DocumentModel, Match } from "@/lib/api/types";
import { groupsOf, nameOf, placeOf } from "./matches";

const cells = (row: number, texts: string[]) => texts.map((text, col) => ({ id: `t-1:r${row}:c${col}`, text }));
const doc: DocumentModel = {
  version: 1,
  source: { kind: "docx", filename: "report.docx", sha256: "x" },
  locale: "id",
  elements: [
    { id: "p-1", type: "paragraph", text: "Rata-rata T = 1,838 s dan energi 1.043 J atau 1.043,5 mJ." },
    {
      id: "t-1",
      type: "table",
      rows: [
        cells(0, ["Trial", "Mass (g)", "Volume (mL)"]),
        cells(1, ["1", "12.5", "4.0"]),
        cells(2, ["2", "13.1", "4.0"]),
        cells(3, ["Mean", "12.8", "−0.03"]),
      ],
    },
    { id: "p-2", type: "paragraph", text: "g = 9.6 and, again, g = 9.6 m/s²." },
  ],
};

const match = (quantity: string, value: number, decimals: number, anchor: string, more: Partial<Match> = {}): Match => ({
  ...{ quantity, stat: null, value, decimals, unit: null, computed: value, exact: true },
  anchor: { id: anchor },
  ...more,
});
/** The text around the place, with the number in brackets. */
const shown = (m: Match) => {
  const place = placeOf(doc, m);
  if (!place) return null;
  const texts = doc.elements.flatMap((el) => (el.type === "table" ? el.rows.flat() : [el]));
  const text = texts.find((t) => t.id === place.id)!.text;
  return `${place.id} ${text.slice(0, place.start)}[${text.slice(place.start, place.end)}]${text.slice(place.end)}`;
};

describe("placeOf", () => {
  it("finds the number as the report writes it", () => {
    expect(shown(match("T", 1.838, 3, "p-1"))).toBe("p-1 Rata-rata T = [1,838] s dan energi 1.043 J atau 1.043,5 mJ.");
    expect(shown(match("E", 1043.5, 1, "p-1"))).toBe("p-1 Rata-rata T = 1,838 s dan energi 1.043 J atau [1.043,5] mJ.");
    expect(shown(match("Mass, row 1", 12.5, 1, "t-1:r1:c1"))).toBe("t-1:r1:c1 [12.5]");
    expect(shown(match("b", -0.03, 2, "t-1:r3:c2"))).toBe("t-1:r3:c2 −[0.03]");
  });

  it("finds the one cell with the number when the claim names the table", () => {
    expect(shown(match("Mass", 12.8, 1, "t-1"))).toBe("t-1:r3:c1 [12.8]");
    // Two cells hold a 4.0, and only one of them was recomputed.
    expect(shown(match("Volume", 4, 1, "t-1"))).toBeNull();
  });

  it("does not take the last row number for the number of readings", () => {
    expect(shown(match("Mass", 2, 0, "t-1"))).toBe("t-1:r2:c0 [2]");
    expect(shown(match("Mass", 2, 0, "t-1", { stat: "n" }))).toBeNull();
  });

  it("gives no place when the number stands there twice, only within another one, or not at all", () => {
    expect(shown(match("g", 9.6, 1, "p-2"))).toBeNull();
    expect(shown(match("x", 43, 0, "p-1"))).toBeNull();
    expect(shown(match("x", 7.7, 1, "p-1"))).toBeNull();
    expect(shown(match("x", 7.7, 1, "p-99"))).toBeNull();
  });
});

describe("groupsOf", () => {
  it("follows the report, with the cells that one formula gives together", () => {
    const list = [
      match("g", 9.6, 1, "p-2"),
      match("Density, row 1", 3.1, 1, "t-1:r1:c2"),
      match("Mass, row 1", 12.5, 1, "t-1:r1:c1"),
      match("Mass, row 2", 13.1, 1, "t-1:r2:c1"),
      match("T", 1.838, 3, "p-1", { stat: "mean" }),
      match("Mass", 12.8, 1, "t-1", { stat: "mean" }),
    ];
    expect(groupsOf(doc, list).map((g) => [g.name, g.matches.map(nameOf)])).toEqual([
      ["T (mean)", ["T (mean)"]],
      ["Mass (mean)", ["Mass (mean)"]],
      ["Mass", ["Mass, row 1", "Mass, row 2"]],
      ["Density, row 1", ["Density, row 1"]],
      ["g", ["g"]],
    ]);
  });
});

describe("nameOf", () => {
  it("names the statistic in words", () => {
    expect(nameOf(match("T", 1, 0, "p-1", { stat: "se" }))).toBe("T (SE)");
    expect(nameOf(match("R", 1, 0, "p-1", { stat: "r2" }))).toBe("R (r²)");
    expect(nameOf(match("g", 1, 0, "p-1", { stat: "percent_error" }))).toBe("g (percent error)");
    expect(nameOf(match("g", 1, 0, "p-1", { stat: "value" }))).toBe("g");
    expect(nameOf(match("Slope", 1, 0, "p-1", { stat: "slope" }))).toBe("Slope");
  });
});
