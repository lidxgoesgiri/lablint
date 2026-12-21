import type { Fingerprint, Flag, Measured, Severity, TraceStep } from "@/lib/api/types";

/** Check names from PRD 10.2. */
export const CHECKS: Record<string, string> = {
  "A-01": "Descriptive statistics",
  "A-02": "Derived quantity",
  "B-01": "Uncertainty propagation",
  "B-02": "Missing uncertainty",
  "D-01": "Formula dimensions",
  "D-02": "Inconsistent units",
  "E-01": "Significant figures of the uncertainty",
  "E-02": "Value rounding",
  "F-01": "Linear regression",
  "G-01": "Claims agreement, data disagree",
  "G-02": "Claims disagreement, data agree",
  "G-03": "Percent error without uncertainty",
  "G-04": "Percent error value",
  "H-01": "Precision beyond instrument resolution",
  "H-02": "Duplicate rows",
  "H-03": "Impossible mean (GRIM)",
};

/** Error fingerprints from PRD 10.4. */
export const FINGERPRINTS: Record<string, string> = {
  "M-01": "Power factor dropped",
  "M-02": "Absolute uncertainties added in a product or quotient",
  "M-03": "SD and SE swapped",
  "M-04": "Population and sample SD swapped",
  "M-05": "Wrong unit prefix",
  "M-06": "Rounding in the middle of the calculation",
  "M-07": "Relative uncertainty written as absolute",
  "M-08": "Percent and fraction swapped",
  "M-09": "Propagation convention swapped",
  "M-10": "Half range used as uncertainty",
  "M-11": "Degrees and radians swapped",
  "M-12": "Regression axes swapped",
};

export const SEVERITIES: Severity[] = ["error", "warning", "info"];
export const SEVERITY_LABEL: Record<Severity, string> = { error: "Error", warning: "Warning", info: "Info" };

export function formatNumber(value: number): string {
  // Engine floats such as 1.8375000000000001 are shown with 6 significant digits.
  return String(Number(value.toPrecision(6)));
}

const RAISED: Record<string, string> = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };

/** A unit as a report prints it: `m/s^2` reads m/s². Only whole-number exponents; the rest stay as typed. */
export function formatUnit(unit: string): string {
  return unit.replace(/\^(-?\d+)(?![\d.])/g, (_, power: string) => [...power].map((c) => RAISED[c]).join(""));
}

export function formatMeasured(m: Measured | null): string {
  if (!m || m.value === null) return "–";
  const u = m.uncertainty === null ? "" : ` ± ${formatNumber(m.uncertainty)}`;
  return `${formatNumber(m.value)}${u}${m.unit ? ` ${formatUnit(m.unit)}` : ""}`;
}

function formatValue(value: unknown): string {
  if (typeof value === "number") return formatNumber(value);
  if (Array.isArray(value)) {
    const [v, u, unit] = value;
    if (value.length === 3 && typeof v === "number" && typeof u === "number" && typeof unit === "string") {
      return `${formatNumber(v)} ± ${formatNumber(u)} ${formatUnit(unit)}`;
    }
    return `[${value.map(formatValue).join(", ")}]`;
  }
  if (value === null || value === undefined) return "–";
  return String(value);
}

/** One trace step as "name: key = value, …", used on screen and in the copied text. */
export function formatStep(step: TraceStep): { name: string; detail: string } {
  const detail = Object.entries(step)
    .filter(([key]) => key !== "step")
    .map(([key, value]) => `${key} = ${formatValue(value)}`)
    .join(", ");
  return { name: step.step.replaceAll("_", " "), detail };
}

/** The known mistakes that reproduce the reported number, most likely first. Often there is none. */
export function namedMistakes(flag: Flag): (Fingerprint & { code: string })[] {
  return [flag.fingerprint, ...flag.alternatives].filter((f): f is Fingerprint & { code: string } => !!f?.code);
}

/** Plain-text calculation trace that a student can paste anywhere (FR-RS-2). */
export function traceToText(flag: Flag): string {
  const title = [flag.check, CHECKS[flag.check], flag.quantity].filter(Boolean).join(" · ");
  const lines = [`${title} (${flag.severity})`];
  if (flag.reported) lines.push(`Reported: ${formatMeasured(flag.reported)}`);
  if (flag.expected) lines.push(`Expected: ${formatMeasured(flag.expected)}`);
  lines.push("Trace:");
  flag.trace.forEach((step, i) => {
    const { name, detail } = formatStep(step);
    lines.push(`  ${i + 1}. ${name}${detail ? `: ${detail}` : ""}`);
  });
  const [mistake] = namedMistakes(flag);
  if (mistake) lines.push(`Fingerprint: ${mistake.code} ${FINGERPRINTS[mistake.code]} (${mistake.confidence})`);
  lines.push(`Explanation: ${flag.explanation}`);
  return lines.join("\n");
}

export function countBySeverity(flags: Flag[]): Record<Severity, number> {
  const counts: Record<Severity, number> = { error: 0, warning: 0, info: 0 };
  for (const f of flags) counts[f.severity] += 1;
  return counts;
}
