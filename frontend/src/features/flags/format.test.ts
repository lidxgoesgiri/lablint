import { describe, expect, it } from "vitest";
import { bandul } from "@/features/landing/data";
import { formatMeasured, formatNumber, formatStep, traceToText } from "./format";

const b01 = bandul.flags.find((f) => f.check === "B-01")!;

describe("format", () => {
  it("trims float noise to 6 significant digits", () => {
    expect(formatNumber(1.8375000000000001)).toBe("1.8375");
    expect(formatNumber(0.0469612)).toBe("0.0469612");
  });

  it("formats reported and expected values", () => {
    expect(formatMeasured(b01.reported)).toBe("9.35 ± 0.03 m/s^2");
    expect(formatMeasured(null)).toBe("–");
  });

  it("formats input triples in a trace step", () => {
    const inputs = b01.trace.find((s) => s.step === "inputs")!;
    expect(formatStep(inputs).detail).toBe("L = 0.8 ± 0.002 m, T = 1.8375 ± 0.004 s");
  });

  it("turns a flag into copyable plain text", () => {
    const text = traceToText(b01);
    expect(text).toContain("B-01 · Uncertainty propagation · g (error)");
    expect(text).toContain("Reported: 9.35 ± 0.03 m/s^2");
    expect(text).toContain("Expected: 9.35 ± 0.05 m/s^2");
    expect(text).toContain("1. formula: target = g, expr = 4*pi^2*L/T^2");
    expect(text).toContain("Fingerprint: M-01 Power factor dropped (likely)");
    expect(text).toContain(`Explanation: ${b01.explanation}`);
  });
});
