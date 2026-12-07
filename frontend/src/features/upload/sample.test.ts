import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { SAMPLE } from "./sample";

it("serves a valid DOCX sample report from public/", () => {
  const served = readFileSync(`public${SAMPLE.url}`);
  // DOCX files are ZIP archives starting with PK\x03\x04.
  expect(served.subarray(0, 4).equals(Buffer.from([0x50, 0x4b, 0x03, 0x04]))).toBe(true);
  expect(served.length).toBeGreaterThan(1000);
});
