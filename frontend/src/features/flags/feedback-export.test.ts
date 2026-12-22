import { describe, expect, it } from "vitest";
import { bandul } from "@/features/landing/data";
import type { Claims, Flag, RejectedItem } from "@/lib/api/types";
import { feedbackFilename, feedbackMarkdown, feedbackOf } from "./feedback-export";

const claims: Claims = { graph: bandul.graph, rejected: [] };
const leftOut: RejectedItem = {
  kind: "claim",
  reason: "number",
  detail: "claim g: 9.62 is not in the source text",
  item: { quantity: "g", source_text: "g = 9.62 ± 0.06 m/s²" },
};

describe("feedbackOf", () => {
  it("lists every flag with its numbers, likely mistake and trace", () => {
    const f = feedbackOf("demo-pendulum.docx", bandul.flags, claims);
    expect(f.title).toBe("LabLint feedback: demo-pendulum.docx");
    expect(f.summary).toBe("3 errors, 0 warnings, 0 info.");
    const b01 = f.items.find((i) => i.heading.startsWith("B-01"));
    expect(b01).toMatchObject({
      heading: "B-01 Uncertainty propagation · g",
      severity: "Error",
      reported: "9.35 ± 0.03 m/s²",
      expected: "9.35 ± 0.05 m/s²",
      fingerprint: "M-01 Power factor dropped (likely)",
    });
    expect(b01?.trace[0]).toEqual({ name: "formula", detail: "target = g, expr = 4*pi^2*L/T^2" });
    expect(f.notRead).toEqual([]);
  });

  it("names no mistake when none reproduces the number", () => {
    const unknown = { ...bandul.flags[0], fingerprint: { code: null, confidence: "unclassified" } } as Flag;
    expect(feedbackOf("r.docx", [unknown]).items[0].fingerprint).toBeNull();
    expect(feedbackMarkdown(feedbackOf("r.docx", [unknown]))).not.toMatch(/null|Unknown/);
  });

  it("does not call a report clean while part of it was not read", () => {
    expect(feedbackOf("r.docx", [], claims).summary).toBe("Every claim LabLint could recompute matches the report.");
    const f = feedbackOf("r.docx", [], { ...claims, rejected: [leftOut] });
    expect(f.summary).toMatch(/not an all-clear/);
    expect(f.notRead).toEqual([
      'Claim "g = 9.62 ± 0.06 m/s²": A number given for it is not written at that place in the report.',
    ]);
  });
});

describe("feedbackMarkdown", () => {
  const md = feedbackMarkdown(feedbackOf("demo-pendulum.docx", bandul.flags, { ...claims, rejected: [leftOut] }));

  it("reads as a report a teaching assistant can paste", () => {
    expect(md.startsWith("# LabLint feedback: demo-pendulum.docx\n\n3 errors, 0 warnings, 0 info.\n")).toBe(true);
    expect(md).toContain("## 2. B-01 Uncertainty propagation · g (Error)");
    expect(md).toContain("- Reported: 9.35 ± 0.03 m/s²\n- Expected: 9.35 ± 0.05 m/s²");
    expect(md).toContain("1. formula: `target = g, expr = 4*pi^2*L/T^2`");
    expect(md).toContain('## Not read safely\n\n- Claim "g = 9.62 ± 0.06 m/s²"');
  });

  it("keeps formulas in explanations from turning into emphasis", () => {
    const a02 = { ...bandul.flags[0], explanation: "g recomputed from 4*pi^2*L/T^2 is 9.35." } as Flag;
    expect(feedbackMarkdown(feedbackOf("r.docx", [a02]))).toContain("g recomputed from 4\\*pi^2\\*L/T^2 is 9.35.");
  });
});

it("names the download after the report", () => {
  expect(feedbackFilename("demo-pendulum.docx")).toBe("demo-pendulum-feedback.md");
  expect(feedbackFilename("lab 3.final.pdf")).toBe("lab 3.final-feedback.md");
});
