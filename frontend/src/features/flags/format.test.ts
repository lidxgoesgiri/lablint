import { describe, expect, it } from "vitest";
import { bandul } from "@/features/landing/data";
import { comparedWith, formatMeasured, formatNumber, formatTrace, formatUnit, traceToText } from "./format";

const b01 = bandul.flags.find((f) => f.check === "B-01")!;
const g01 = bandul.flags.find((f) => f.check === "G-01")!;

describe("format", () => {
  it("trims float noise to 6 significant digits", () => {
    expect(formatNumber(1.8375000000000001)).toBe("1.8375");
    expect(formatNumber(0.0469612)).toBe("0.0469612");
  });

  it("prints numbers that are too long to read as a power of ten", () => {
    expect(formatNumber(2.03e8)).toBe("2.03 × 10⁸");
    expect(formatNumber(-4.53e-7)).toBe("-4.53 × 10⁻⁷");
    expect(formatNumber(1013250)).toBe("1013250");
    expect(formatNumber(0.000302)).toBe("0.000302");
    expect(formatNumber(0)).toBe("0");
  });

  it("prints whole-number exponents of a unit raised, and leaves any other as written", () => {
    expect(formatUnit("m/s^2")).toBe("m/s²");
    expect(formatUnit("kg*m^2/s^-2")).toBe("kg*m²/s⁻²");
    expect(formatUnit("m^10")).toBe("m¹⁰");
    expect(formatUnit("m^2.5")).toBe("m^2.5");
    expect(formatUnit("m^(1/2)")).toBe("m^(1/2)");
    expect(formatUnit("kΩ")).toBe("kΩ");
    expect(formatUnit("percent")).toBe("%");
  });

  it("formats reported and expected values", () => {
    expect(formatMeasured(b01.reported)).toBe("9.35 ± 0.03 m/s²");
    expect(formatMeasured(null)).toBe("–");
  });

  it("prints a dash for a reading without a value, as H-03 sends for the expected mean", () => {
    // No single mean is the expected one when the reported mean is impossible, so the engine sends none.
    const h03 = { ...b01, check: "H-03", expected: { value: null, uncertainty: null, unit: "A" } };
    expect(formatMeasured(h03.expected)).toBe("–");
    expect(traceToText(h03)).toContain("Expected: –");
  });

  it("formats input triples in a trace step", () => {
    const inputs = formatTrace(b01).find((s) => s.name === "inputs");
    expect(inputs?.detail).toBe("L = 0.8 ± 0.002 m, T = 1.8375 ± 0.004 s");
  });

  it("writes the engine's own words out and keeps the names of the report", () => {
    const trace = formatTrace(g01);
    expect(trace[0]).toEqual({ name: "reference", detail: "name = g_ref, value = 9.81, uncertainty = 0" });
    expect(trace[1].detail).toContain("rule = z score, statistic = 15.3, result = incompatible");
    // Whether the two verdicts differ is a note of the engine to itself, and both are printed.
    expect(trace.map((s) => s.name)).toEqual(["reference", "with reported", "with recomputed"]);
    expect(formatTrace(b01).find((s) => s.name === "round")?.detail).toBe("rule = one or two if leading one, result = 0.05");
  });

  it("holds a conclusion against the reference it talks about", () => {
    expect(comparedWith(b01)).toEqual({ label: "Expected", value: b01.expected });
    expect(comparedWith(g01)).toEqual({ label: "Reference", value: { value: 9.81, uncertainty: null, unit: "m/s^2" } });
    const measured = { ...g01, trace: [{ step: "reference", name: "g_ref", value: 9.78, uncertainty: 0.02 }] };
    expect(formatMeasured(comparedWith(measured)!.value)).toBe("9.78 ± 0.02 m/s²");
    expect(comparedWith({ ...b01, expected: null })).toBeNull();
    expect(traceToText(g01)).toContain("Reported: 9.35 ± 0.03 m/s²\nReference: 9.81 m/s²\n");
    expect(traceToText(g01)).not.toMatch(/Expected|z_score/);
  });

  it("turns a flag into copyable plain text", () => {
    const text = traceToText(b01);
    expect(text).toContain("B-01 · Uncertainty propagation · g (error)");
    expect(text).toContain("Reported: 9.35 ± 0.03 m/s²");
    expect(text).toContain("Expected: 9.35 ± 0.05 m/s²");
    // The formula stays in the syntax the student types it in.
    expect(text).toContain("1. formula: target = g, expr = 4*pi^2*L/T^2");
    expect(text).toContain("Fingerprint: M-01 Power factor dropped (likely)");
    expect(text).toContain(`Explanation: ${b01.explanation}`);
  });
});
