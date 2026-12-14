import { KIND, WHY, splitLeftOut } from "@/features/claim-review/left-out";
import type { Claims, Flag, RejectedItem } from "@/lib/api/types";
import { CHECKS, FINGERPRINTS, SEVERITY_LABEL, countBySeverity, formatMeasured, formatStep } from "./format";

export type FeedbackItem = {
  heading: string;
  severity: string;
  reported: string | null;
  expected: string | null;
  fingerprint: string | null;
  explanation: string;
  trace: { name: string; detail: string }[];
};

/** What the results page says, as plain data for the Markdown file and the printed report. */
export type Feedback = { title: string; summary: string; items: FeedbackItem[]; notRead: string[] };

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const quote = (r: RejectedItem) => (typeof r.item.source_text === "string" ? ` "${r.item.source_text}"` : "");

export function feedbackOf(filename: string, flags: Flag[], claims?: Claims): Feedback {
  const { out, kept } = claims ? splitLeftOut(claims.rejected, claims.graph) : { out: [], kept: [] };
  const counts = countBySeverity(flags);
  // Same rule as the results page: no flag is not a pass while items were left out.
  const summary = flags.length
    ? `${plural(counts.error, "error")}, ${plural(counts.warning, "warning")}, ${counts.info} info.`
    : claims?.rejected.length
      ? "Nothing was flagged in what LabLint could read. Part of the report was not read safely, so this is not an all-clear."
      : "Every claim LabLint could recompute matches the report.";
  return {
    title: `LabLint feedback: ${filename}`,
    summary,
    items: flags.map((f) => ({
      heading: [`${f.check} ${CHECKS[f.check] ?? ""}`.trim(), f.quantity].filter(Boolean).join(" · "),
      severity: SEVERITY_LABEL[f.severity],
      reported: f.reported ? formatMeasured(f.reported) : null,
      expected: f.expected ? formatMeasured(f.expected) : null,
      fingerprint: f.fingerprint
        ? [f.fingerprint, ...f.alternatives]
            .map((p) => `${p.code} ${FINGERPRINTS[p.code] ?? "Unknown"} (${p.confidence})`)
            .join("; ")
        : null,
      explanation: f.explanation,
      trace: f.trace.map(formatStep),
    })),
    notRead: [
      ...out.map((r) => `${KIND[r.kind]}${quote(r)}: ${WHY[r.reason] ?? r.detail}`),
      ...kept.map((r) => `${KIND[r.kind]}${quote(r)}: checked without a number that could not be read safely.`),
    ],
  };
}

// Formulas such as 4*pi^2*L/T^2 sit in the prose; unescaped, Markdown would read the stars as emphasis.
const prose = (text: string) => text.replace(/[\\`*]/g, (c) => `\\${c}`);

/** Markdown that reads as plain text too, for an LMS comment box, a README or an issue. */
export function feedbackMarkdown(f: Feedback): string {
  const lines = [`# ${prose(f.title)}`, "", f.summary];
  f.items.forEach((item, i) => {
    lines.push("", `## ${i + 1}. ${prose(item.heading)} (${item.severity})`, "");
    if (item.reported) lines.push(`- Reported: ${item.reported}`);
    if (item.expected) lines.push(`- Expected: ${item.expected}`);
    if (item.fingerprint) lines.push(`- Error fingerprint: ${item.fingerprint}`);
    lines.push("", prose(item.explanation), "", "Calculation trace:", "");
    item.trace.forEach((s, j) => lines.push(`${j + 1}. ${s.name}${s.detail ? `: \`${s.detail}\`` : ""}`));
  });
  if (f.notRead.length) lines.push("", "## Not read safely", "", ...f.notRead.map((l) => `- ${prose(l)}`));
  lines.push("", "---", "", "Checked with LabLint. Every number above is recomputed from the report's own data.");
  return `${lines.join("\n")}\n`;
}

export function feedbackFilename(filename: string): string {
  return `${filename.replace(/\.[^./\\]+$/, "")}-feedback.md`;
}
