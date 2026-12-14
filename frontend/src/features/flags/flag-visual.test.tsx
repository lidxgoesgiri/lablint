import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { bandul, ohm } from "@/features/landing/data";
import type { Flag } from "@/lib/api/types";
import { FlagVisual, compatibilityData, niceTicks, regressionData } from "./flag-visual";

afterEach(cleanup);

const flagOf = (flags: Flag[], check: string) => {
  const flag = flags.find((f) => f.check === check);
  if (!flag) throw new Error(`no ${check} flag in the fixture`);
  return flag;
};
const g01 = flagOf(bandul.flags, "G-01");
const f01 = flagOf(ohm.flags, "F-01");

describe("niceTicks", () => {
  it("steps by 1, 2 or 5 times a power of ten", () => {
    expect(niceTicks(0, 10, 5)).toEqual([0, 2, 4, 6, 8, 10]);
    expect(niceTicks(9.3, 9.86, 4)).toEqual([9.4, 9.6, 9.8]);
  });
});

describe("compatibilityData", () => {
  it("reads the reference and both verdicts from a G-01 trace", () => {
    expect(compatibilityData(g01)).toEqual({
      reference: { name: "g_ref", value: 9.81, uncertainty: 0 },
      rows: [
        { label: "Reported", value: 9.35, uncertainty: 0.03, rule: "z_score", statistic: 15.3333, result: "incompatible" },
        {
          label: "Recomputed",
          value: 9.35395,
          uncertainty: 0.0469612,
          rule: "z_score",
          statistic: 9.71122,
          result: "incompatible",
        },
      ],
    });
  });

  it("gives nothing when a step is missing or not a number", () => {
    expect(compatibilityData({ ...g01, trace: g01.trace.slice(1) })).toBeNull();
    const broken = g01.trace.map((s) => (s.step === "with_recomputed" ? { ...s, value: "n/a" } : s));
    expect(compatibilityData({ ...g01, trace: broken })).toBeNull();
  });
});

describe("regressionData", () => {
  it("refits the columns and draws the reported slope in column units", () => {
    const data = regressionData(f01, ohm.graph);
    expect(data?.x.name).toBe("I");
    expect(data?.y.name).toBe("V");
    expect(data?.x.values).toHaveLength(7);
    // The trace gives the recomputed slope in ohm, while the columns are volts against milliamps.
    expect((data?.fit.slope ?? 0) * 1000).toBeCloseTo(226.376, 2);
    expect(data?.reported?.slope).toBeCloseTo(0.2264 / 1000, 9);
    expect(data?.reportedLabel).toBe("Reported slope");
    // Like every least-squares line, the reported slope's line goes through the centre of the data.
    const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
    const [mx, my] = [mean(data!.x.values), mean(data!.y.values)];
    expect(data!.reported!.slope * mx + data!.reported!.intercept).toBeCloseTo(my, 9);
  });

  it("keeps a swapped-axes slope on the chart, crossing the data at its centre", () => {
    // y = 0.25·x read with the axes swapped: the reported slope is 1 / 0.25 = 4 (M-12).
    const x = [1, 2, 3, 4, 5];
    const swapped: Flag = {
      ...f01,
      reported: { value: 4, uncertainty: null, unit: "V/s" },
      trace: [
        { step: "fit", method: "linregress", x: "t", y: "V", n: 5 },
        { step: "result", stat: "slope", value: 0.25, uncertainty: 0, unit: "V/s" },
      ],
    };
    const graph = {
      ...ohm.graph,
      quantities: [
        { name: "t", kind: "data_column" as const, unit: "s", values: x, anchor_id: "t1", source_text: "t (s)" },
        { name: "V", kind: "data_column" as const, unit: "V", values: x.map((v) => 0.25 * v), anchor_id: "t1", source_text: "V (V)" },
      ],
    };
    expect(regressionData(swapped, graph)?.reported).toEqual({ slope: 4, intercept: 0.75 - 4 * 3 });
    render(<FlagVisual flag={swapped} graph={graph} />);
    expect(screen.queryByText(/runs outside this view/)).toBeNull();
  });

  it("gives nothing without the claim graph or when a column is missing", () => {
    expect(regressionData(f01, undefined)).toBeNull();
    const graph = { ...ohm.graph, quantities: ohm.graph.quantities.filter((q) => q.name !== "V") };
    expect(regressionData(f01, graph)).toBeNull();
  });
});

describe("FlagVisual", () => {
  it("plots the reported and recomputed intervals against the reference for G-01", () => {
    render(<FlagVisual flag={g01} />);
    const plot = screen.getByRole("img", { name: /g_ref/ });
    expect(plot.getAttribute("aria-label")).toMatch(/Reported 9\.35 ± 0\.03/);
    expect(plot.getAttribute("aria-label")).toMatch(/z = 9\.71/);
    expect(within(plot).getByText("Recomputed")).toBeTruthy();
  });

  it("plots the data, the recomputed fit and the reported slope for F-01", () => {
    const { container } = render(<FlagVisual flag={f01} graph={ohm.graph} />);
    expect(screen.getByRole("img", { name: /V against I/ })).toBeTruthy();
    expect(container.querySelectorAll("circle")).toHaveLength(7);
    expect(screen.getByText("Recomputed fit")).toBeTruthy();
    expect(screen.getByText("Reported slope")).toBeTruthy();
  });

  it("draws nothing for other checks", () => {
    const { container } = render(<FlagVisual flag={flagOf(bandul.flags, "B-01")} />);
    expect(container.innerHTML).toBe("");
  });
});
