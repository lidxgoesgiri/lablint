import { describe, expect, it } from "vitest";
import type { Claim, Claims, DocumentModel, Flag, Match, Quantity, RejectedItem } from "@/lib/api/types";
import { uncheckedOf } from "./unchecked";

const cells = (row: number, texts: string[]) => texts.map((text, col) => ({ id: `t-1:r${row}:c${col}`, text }));
const doc: DocumentModel = {
  version: 1,
  source: { kind: "docx", filename: "report.docx", sha256: "x" },
  locale: "id",
  elements: [
    { id: "p-1", type: "paragraph", text: "Laju rata-rata = 32,0 / 1,00 = 32,0 mL/menit" },
    { id: "t-1", type: "table", rows: [cells(0, ["", "Laju awal"]), cells(1, ["A", "56,0"]), cells(2, ["B", "26,0"])] },
    { id: "p-2", type: "paragraph", text: "Pulih dalam 2 menit 10 detik." },
  ],
};

const claim = (quantity: string, value: number, source_text: string, more: Partial<Claim> = {}): Claim => ({
  ...{ quantity, stat: "value", value, decimals: 1, anchor_id: "p-1", source_text },
  ...more,
});
const kept = (reason: RejectedItem["reason"], c: Claim): RejectedItem => ({ kind: "claim", reason, detail: "", item: { ...c } });
const match = (value: number, id = "p-9"): Match => ({
  ...{ quantity: "x", stat: null, value, decimals: 1, unit: null, computed: value, exact: true },
  anchor: { id },
});
const flag = (value: number) => ({ anchor: { id: "p-9" }, reported: { value, uncertainty: null, unit: null } }) as Flag;

const read = (graph: Partial<Claims["graph"]>, rejected: RejectedItem[] = []): Claims => ({
  graph: { version: 1, quantities: [], formulas: [], claims: [], statements: [], ...graph },
  rejected,
});
const texts = (claims: Claims, matches: Match[] = [], flags: Flag[] = []) =>
  uncheckedOf(doc, claims, matches, flags).map((u) => u.text);

describe("uncheckedOf", () => {
  const rate = claim("rate_avg", 32, "Laju rata-rata = 32,0 / 1,00 = 32,0 mL/menit");

  it("lists a stated result that was neither recomputed nor flagged, in the words of the report", () => {
    expect(uncheckedOf(doc, read({ claims: [rate] }), [match(56)], [])).toEqual([{ text: rate.source_text, anchorId: "p-1" }]);
    expect(texts(read({ claims: [rate] }), [match(32)])).toEqual([]);
    expect(texts(read({ claims: [rate] }), [], [flag(32)])).toEqual([]);
  });

  it("counts a number that is written again as checked, in another unit or rounded", () => {
    const again = (value: number) => read({ claims: [claim("E", value, "Hasil akhir percobaan")] });
    expect(texts(again(78900), [match(78.9)])).toEqual([]);
    expect(texts(again(78.9), [match(78.92)])).toEqual([]);
    expect(texts(again(78.9), [match(78.96)])).toHaveLength(1);
    // Too short to tell a rounded copy from another number.
    expect(texts(again(6), [match(6.2)])).toHaveLength(1);
  });

  it("lists each number and each line of the report once", () => {
    const mean = claim("P", 116.3, "sistol 116,3 ± 6,2");
    const sd = claim("P", 6.2, "sistol 116,3 ± 6,2", { stat: "sd" });
    expect(texts(read({ claims: [mean, sd, claim("P_akhir", 116.3, "kesimpulan: 116,3 mmHg")] }))).toEqual(["sistol 116,3 ± 6,2"]);
  });

  it("lists the results that the validators kept out, and no inputs or formulas", () => {
    const loss: Quantity = { name: "loss", kind: "derived", unit: "dB", value: 5.9, anchor_id: "p-1", source_text: "turun 5,9 dB per kelipatan" };
    const item = (q: Quantity): RejectedItem => ({ kind: "quantity", reason: "unit", detail: "", item: { ...q } });
    const formula: RejectedItem = { kind: "formula", reason: "formula", detail: "", item: { target: "g", source_text: "g = 4π²L/T²" } };
    expect(texts(read({}, [kept("unit", rate), item(loss), item({ ...loss, kind: "constant" }), item({ ...loss, value: null }), formula]))).toEqual([
      rate.source_text,
      loss.source_text,
    ]);
  });

  it("does not take the data for results", () => {
    const column: Quantity = { name: "T", kind: "data_column", unit: "s", values: [2.1, 2.3], anchor_id: "t-1", source_text: "T (s)" };
    const all = read({ quantities: [column], claims: [claim("T", 2.1, "percobaan 1"), claim("T", 2, "n = 2", { stat: "n" })] });
    expect(texts(all)).toEqual([]);
    expect(texts(read({ quantities: [column], claims: [claim("T", 2.2, "rata-rata", { stat: "mean" })] }))).toHaveLength(1);
  });

  it("says what a bare number is, and gives the number when only the table has it", () => {
    expect(texts(read({ claims: [claim("t_kecil", 0.14, "16,80 ± 0,14", { stat: "sd" })] }))).toEqual(["t_kecil (SD): 16,80 ± 0,14"]);
    // An equation says it itself.
    expect(texts(read({ claims: [claim("alpha", 2.2, "α = 2,2 × 10⁻⁵ /K")] }))).toEqual(["α = 2,2 × 10⁻⁵ /K"]);
    const b = claim("rate_B", 26, "Laju awal", { anchor_id: "t-1" });
    expect(uncheckedOf(doc, read({}, [kept("number", b)]), [], [])).toEqual([{ text: "Laju awal: 26,0", anchorId: "t-1:r2:c1" }]);
    // The reading's own number is not in the report, so only the words are.
    const recovery = claim("recovery", 130, "2 menit 10 detik", { anchor_id: "p-2" });
    expect(texts(read({}, [kept("number", recovery)]))).toEqual(["2 menit 10 detik"]);
  });

  it("lists table lines whose formula did not fit, and conclusions", () => {
    const misfit: RejectedItem = {
      ...{ kind: "formula", reason: "misfit", detail: "56 / 60 is 0.93, but the table says 0.0389" },
      item: { target: "Laju awal, B", expr: "56 / 60", anchor_id: "t-1:r2:c1", source_text: "Laju awal, B" },
    };
    const agrees: RejectedItem = {
      ...{ kind: "statement", reason: "anchor", detail: "source_text not found at 'p-19'" },
      item: { quantity: "PV", anchor_id: "p-19", source_text: "Hasil sesuai hukum Boyle." },
    };
    expect(uncheckedOf(doc, read({}, [misfit, agrees]), [], [])).toEqual([
      { text: "Laju awal (table)", anchorId: "t-1:r2:c1" },
      // It stands somewhere else than the reading says, so there is no place to lead to.
      { text: "Hasil sesuai hukum Boyle.", anchorId: null },
    ]);
    // The same sentence, read as a result and as a conclusion.
    const words = claim("PV", 6058, "Hasil sesuai hukum Boyle.");
    expect(texts(read({ claims: [words] }, [agrees]))).toEqual(["Hasil sesuai hukum Boyle."]);
  });
});
