import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { SAMPLE } from "./sample";

it("serves the showcase report of samples/ unchanged", () => {
  // The copy in public/ is what a visitor uploads; the one in samples/ is what the engine is tested on.
  const served = readFileSync(`public${SAMPLE.url}`);
  const source = readFileSync(`../samples/synthetic/demo/${SAMPLE.name}`);
  expect(served.equals(source)).toBe(true);
});
