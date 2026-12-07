import { describe, expect, it } from "vitest";
import { bandul } from "@/features/landing/data";
import { formatMeasured, formatNumber, formatStep, formatUnit, traceToText } from "./format";

const b01 = bandul.flags.find((f) => f.check === "B-01")!;

describe("format", () => {
  it("trims float noise to 6 significant digits", () => {
    expect(formatNumber(1.8375000000000001)).toBe("1.8375");
    expect(formatNumber(0.0469612)).toBe("0.0469612");
  });

  it("prints whole-number exponents of a unit raised, and leaves any other as written", () => {
    expect(formatUnit("m/s^2")).toBe("m/s²");
    expect(formatUnit("kg*m^2/s^-2")).toBe("kg*m²/s⁻²");
    expect(formatUnit("m^10")).toBe("m¹⁰");
    expect(formatUnit("m^2.5")).toBe("m^2.5");
    expect(formatUnit("m^(1/2)")).toBe("m^(1/2)");
    expect(formatUnit("kΩ")).toBe("kΩ");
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
    const inputs = b01.trace.find((s) => s.step === "inputs")!;
    expect(formatStep(inputs).detail).toBe("L = 0.8 ± 0.002 m, T = 1.8375 ± 0.004 s");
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
