import { describe, expect, it } from "vitest";
import { GLYPHS, createField, resizeField, stepField, type Field } from "./particle-field";

/** The same numbers every time, in place of Math.random. */
const fixed = (...values: number[]) => {
  let i = 0;
  return () => values[i++ % values.length];
};

describe("createField", () => {
  it("fills the window at the density the effect was drawn for, between a floor and a ceiling", () => {
    const counts = (width: number, height: number) => {
      const field = createField(width, height, fixed(0.5));
      return [field.particles.length, field.beams.length];
    };
    expect(counts(1440, 650)).toEqual([90, 25]);
    expect(counts(390, 844)).toEqual([32, 9]);
    expect(counts(3840, 2160)).toEqual([140, 36]);
    expect(counts(100, 100)).toEqual([12, 4]);
  });

  it("starts every particle and beam inside the field, each particle with a glyph of the set", () => {
    let seed = 1;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const field = createField(800, 600, random);
    expect(field.particles.length * field.beams.length).toBeGreaterThan(0);
    for (const { x, y, glyph } of field.particles) {
      expect(x >= 0 && x <= 800 && y >= 0 && y <= 600).toBe(true);
      expect(GLYPHS).toContain(glyph);
    }
    for (const { x, y } of field.beams) {
      expect(x >= 0 && x <= 800 && y >= 0 && y <= 600).toBe(true);
    }
  });
});

describe("resizeField", () => {
  it("keeps every glyph and beam where it is when the window only changes height", () => {
    const before = createField(800, 600, fixed(0.25, 0.5, 0.75));
    const after = resizeField(before, 800, 640, fixed(0.9));
    expect(after).toEqual({ ...before, height: 640 });
  });

  it("starts over at the new density when the width changes", () => {
    const after = resizeField(createField(800, 600, fixed(0.25)), 1600, 600, fixed(0.5));
    expect([after.width, after.particles.length, after.beams.length]).toEqual([1600, 92, 26]);
    expect(after.particles[0]).toMatchObject({ x: 800, y: 300 });
  });
});

describe("stepField", () => {
  const field = (parts: Partial<Field>): Field => ({ width: 800, height: 600, particles: [], beams: [], ...parts });

  it("lets a particle sink, and brings it back in above the top once it has left at the bottom", () => {
    const f = field({ particles: [{ x: 100, y: 610, vy: 20, glyph: "1" }] });
    stepField(f, 0.05, null, fixed(0.5));
    expect(f.particles[0]).toMatchObject({ x: 100, y: 611 });
    for (let i = 0; i < 10; i++) stepField(f, 0.05, null, fixed(0.5));
    expect(f.particles[0]).toMatchObject({ x: 400, y: -20 });
  });

  it("lets a beam rise, and brings it back in below the bottom once its tail has left at the top", () => {
    const f = field({ beams: [{ x: 100, y: 5, length: 50, speed: 200, alpha: 1 }] });
    stepField(f, 0.05, null, fixed(0.5));
    expect(f.beams[0]).toMatchObject({ x: 100, y: -5 });
    for (let i = 0; i < 5; i++) stepField(f, 0.05, null, fixed(0.5));
    expect(f.beams[0]).toMatchObject({ x: 400, y: 700 });
  });

  it("rewrites the glyphs within the pointer's reach on every step, and leaves the others be", () => {
    const f = field({
      particles: [
        { x: 100, y: 100, vy: 0, glyph: "1" },
        { x: 700, y: 500, vy: 0, glyph: "1" },
      ],
    });
    stepField(f, 0.016, { x: 110, y: 110 }, fixed(0.99));
    expect(f.particles.map((p) => p.glyph)).toEqual([GLYPHS.at(-1), "1"]);
  });

  it("now and then rewrites a glyph nobody points at", () => {
    const f = field({ particles: [{ x: 100, y: 100, vy: 0, glyph: "1" }] });
    // The first number decides that it happens, the second picks the glyph.
    stepField(f, 0.016, null, fixed(0, 0.99));
    expect(f.particles[0].glyph).toBe(GLYPHS.at(-1));
  });

  it("moves nothing further than a twentieth of a second's worth after a long pause", () => {
    const f = field({ particles: [{ x: 100, y: 100, vy: 20, glyph: "1" }] });
    stepField(f, 5, null, fixed(0.5));
    expect(f.particles[0].y).toBe(101);
  });
});
