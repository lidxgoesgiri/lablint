import { describe, expect, it } from "vitest";
import { bandul } from "@/features/landing/data";
import type { Claims, Match, RejectedItem } from "@/lib/api/types";
import { noFlags } from "./no-flags";

const claims: Claims = { graph: bandul.graph, rejected: [] };
const noClaims: Claims = { graph: { version: 1, quantities: [], formulas: [], claims: [], statements: [] }, rejected: [] };
const leftOut: RejectedItem = { kind: "claim", reason: "number", detail: "9.62 is not in the source text", item: {} };
const mean: Match = {
  ...{ quantity: "T", stat: "mean", value: 1.838, decimals: 3, unit: "s", computed: 1.8375, exact: true },
  anchor: { id: "p-7" },
};

describe("noFlags", () => {
  it("counts the results that were recomputed", () => {
    expect(noFlags(claims, [mean, mean])).toEqual({
      clear: true,
      label: "No mistakes found",
      text: "All 2 results LabLint recomputed match the report.",
    });
    expect(noFlags(claims, [mean]).text).toBe("The one result LabLint recomputed matches the report.");
  });

  it("gives no all-clear when nothing in the report could be recomputed", () => {
    // The report states results, but none of them follows from what was read.
    const none = noFlags(claims, []);
    expect(none).toMatchObject({ clear: false, label: "Nothing to check" });
    expect(none.text).toMatch(/^LabLint found no result it could recompute/);
  });

  it("says how many results could not be checked", () => {
    const eight = Array<Match>(8).fill(mean);
    expect(noFlags(claims, eight, 2)).toEqual({
      clear: true,
      label: "No mistakes found",
      text: "All 8 results LabLint recomputed match the report. 2 more could not be checked.",
    });
    // An input that was not read and that no result needs is no reason to hold it back.
    expect(noFlags({ ...claims, rejected: [leftOut] }, eight).clear).toBe(true);
  });

  it("gives no all-clear when more than one result in five was not checked", () => {
    expect(noFlags(claims, Array<Match>(8).fill(mean), 3)).toEqual({
      clear: false,
      label: "No issues in what was checked",
      text: "All 8 results LabLint recomputed match the report, but 3 more could not be checked, so this is not an all-clear.",
    });
  });

  it("goes by the claims for a run whose matches were not kept", () => {
    expect(noFlags(claims, null)).toMatchObject({
      clear: true,
      text: "Every result LabLint could recompute matches the report.",
    });
    expect(noFlags(noClaims, null)).toMatchObject({ clear: false, label: "Nothing to check" });
    const some = noFlags({ ...claims, rejected: [leftOut] }, null);
    expect(some).toMatchObject({ clear: false, label: "No issues in what was checked" });
    expect(some.text).toMatch(/not an all-clear/);
  });
});
