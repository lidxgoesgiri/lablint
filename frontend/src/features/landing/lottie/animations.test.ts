import { describe, expect, it } from "vitest";
import { STILL_FRAME, readReport, recompute, trace } from "./animations";
import { fixed, keyed, type LottieAnimation } from "./build";

/** Every `{ a: 1, k: [...] }` property anywhere in the animation. */
function keyframeLists(node: unknown, found: { t: number }[][] = []): { t: number }[][] {
  if (Array.isArray(node)) node.forEach((child) => keyframeLists(child, found));
  else if (node && typeof node === "object") {
    const record = node as Record<string, unknown>;
    if (record.a === 1 && Array.isArray(record.k)) found.push(record.k as { t: number }[]);
    Object.values(record).forEach((child) => keyframeLists(child, found));
  }
  return found;
}

describe("lottie builder", () => {
  it("writes eased keyframes, a hold, and a plain last keyframe", () => {
    const prop = keyed([
      { t: 0, v: 0, hold: true },
      { t: 10, v: 0 },
      { t: 20, v: [100, 50] },
    ]);
    expect(prop).toEqual({
      a: 1,
      k: [
        { t: 0, s: [0], h: 1 },
        { t: 10, s: [0], i: { x: [0.22], y: [1] }, o: { x: [0.36], y: [0] } },
        { t: 20, s: [100, 50] },
      ],
    });
    expect(fixed(3)).toEqual({ a: 0, k: 3 });
  });
});

describe.each<[string, LottieAnimation]>([
  ["reading a report", readReport],
  ["recomputing a number", recompute],
  ["a calculation trace", trace],
])("illustration: %s", (_name, animation) => {
  it("is a 5 s shape-layer animation the light player can draw", () => {
    expect(animation).toMatchObject({ fr: 30, ip: 0, op: 150, w: 160, h: 120, assets: [] });
    expect(animation.layers.length).toBeGreaterThan(0);
    // Shape layers only: no images, text or precomps, and nothing that needs expressions.
    expect(animation.layers.every((layer) => layer.ty === 4)).toBe(true);
    expect(JSON.stringify(animation)).not.toContain('"x":"');
  });

  it("keeps every keyframe in order and inside the loop", () => {
    const lists = keyframeLists(animation);
    expect(lists.length).toBeGreaterThan(0);
    for (const keys of lists) {
      const times = keys.map((key) => key.t);
      expect(times).toEqual([...times].sort((a, b) => a - b));
      expect(Math.min(...times)).toBeGreaterThanOrEqual(0);
      expect(Math.max(...times)).toBeLessThanOrEqual(animation.op);
    }
  });

  it("has a still frame before anything fades out", () => {
    expect(STILL_FRAME).toBeGreaterThan(110);
    expect(STILL_FRAME).toBeLessThan(132);
  });
});
