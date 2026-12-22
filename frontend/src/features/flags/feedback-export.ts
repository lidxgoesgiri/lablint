import { KIND, WHY, splitLeftOut } from "@/features/claim-review/left-out";
import type { Claims, Flag, Match, RejectedItem } from "@/lib/api/types";
import { CHECKS, FINGERPRINTS, SEVERITY_LABEL, comparedWith, countBySeverity, formatMeasured, formatTrace, namedMistakes } from "./format";
import { noFlags } from "./no-flags";
import type { Unchecked } from "./unchecked";

export type FeedbackItem = {
  heading: string;
  severity: string;
  reported: string | null;
  against: { label: string; value: string } | null;
  fingerprint: string | null;
  explanation: string;
  trace: { name: string; detail: string }[];
};

/** What the results page says, as plain data for the Markdown file and the printed report. */
export type Feedback = { title: string; summary: string; items: FeedbackItem[]; notChecked: string[] };

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const quote = (r: RejectedItem) => (typeof r.item.source_text === "string" ? ` "${r.item.source_text}"` : "");

/** `unchecked` are the results nothing recomputed. A run whose matches were not kept has none, and lists what was left out of it. */
export function feedbackOf(
  filename: string,
  flags: Flag[],
  claims?: Claims,
  matches?: Match[] | null,
  unchecked?: Unchecked[] | null,
): Feedback {
  const { out, kept } = claims && !unchecked ? splitLeftOut(claims.rejected, claims.graph) : { out: [], kept: [] };
  const counts = countBySeverity(flags);
  const others = matches?.length ? ` ${matches.length} other ${matches.length === 1 ? "result matches" : "results match"}.` : "";
  const rest = unchecked?.length ? ` ${unchecked.length} more could not be checked.` : "";
  const summary = flags.length
    ? `${plural(counts.error, "error")}, ${plural(counts.warning, "warning")}, ${counts.info} info.${others}${rest}`
    : noFlags(claims, matches, unchecked?.length).text;
  return {
    title: `LabLint feedback: ${filename}`,
    summary,
    items: flags.map((f) => {
      const against = comparedWith(f);
      return {
        heading: [`${f.check} ${CHECKS[f.check] ?? ""}`.trim(), f.quantity].filter(Boolean).join(" · "),
        severity: SEVERITY_LABEL[f.severity],
        reported: f.reported ? formatMeasured(f.reported) : null,
        against: against && { label: against.label, value: formatMeasured(against.value) },
        fingerprint:
          namedMistakes(f)
            .map((p) => `${p.code} ${FINGERPRINTS[p.code]} (${p.confidence})`)
            .join("; ") || null,
        explanation: f.explanation,
        trace: formatTrace(f),
      };
    }),
    notChecked: [
      ...(unchecked ?? []).map((u) => u.text),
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
    if (item.against) lines.push(`- ${item.against.label}: ${item.against.value}`);
    if (item.fingerprint) lines.push(`- Error fingerprint: ${item.fingerprint}`);
    lines.push("", prose(item.explanation), "", "Calculation trace:", "");
    item.trace.forEach((s, j) => lines.push(`${j + 1}. ${s.name}${s.detail ? `: \`${s.detail}\`` : ""}`));
  });
  if (f.notChecked.length) lines.push("", "## Not checked", "", ...f.notChecked.map((l) => `- ${prose(l)}`));
  lines.push("", "---", "", "Checked with LabLint. Every number above is recomputed from the report's own data.");
  return `${lines.join("\n")}\n`;
}

export function feedbackFilename(filename: string): string {
  return `${filename.replace(/\.[^./\\]+$/, "")}-feedback.md`;
}
