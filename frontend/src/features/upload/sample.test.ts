import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { SAMPLES } from "./sample";

// Each sample is a report of samples/, byte for byte, so its expected flags are the ground truth
// the golden tests check.
const SOURCES: Record<string, string> = {
  "/samples/demo-pendulum.docx": "../samples/synthetic/demo/demo-bandul.docx",
  "/samples/demo-projectile.docx": "../samples/varied/projectile-01.docx",
  "/samples/demo-ohms-clean.docx": "../samples/synthetic/bersih/bersih-02.docx",
};

it("offers one sample with mistakes for a lab profile, one for the general lab, and one without mistakes", () => {
  expect(SAMPLES.map((s) => [s.label, s.lab])).toEqual([
    ["Pendulum", "pendulum"],
    ["Projectile · General lab", "general"],
    ["Ohm's law · Clean", "ohms_law"],
  ]);
});

it("serves every sample from public/ as the report of samples/ it was copied from", () => {
  for (const sample of SAMPLES) {
    const served = readFileSync(`public${sample.url}`);
    // DOCX files are ZIP archives starting with PK\x03\x04.
    expect(served.subarray(0, 4).equals(Buffer.from([0x50, 0x4b, 0x03, 0x04])), sample.url).toBe(true);
    expect(served.equals(readFileSync(SOURCES[sample.url])), sample.url).toBe(true);
    expect(sample.url.endsWith(sample.name)).toBe(true);
  }
});
