/**
 * The moving part of the landing page's background: glyphs that sink slowly, and beams that rise
 * fast. Only positions live here. particle-backdrop.tsx draws them.
 */
export type Pointer = { x: number; y: number };
export type Particle = { x: number; y: number; /** px per second, downward */ vy: number; glyph: string };
export type Beam = { x: number; y: number; length: number; /** px per second, upward */ speed: number; alpha: number };
export type Field = { width: number; height: number; particles: Particle[]; beams: Beam[] };

/** What a lab report is made of: digits and the signs around them. */
export const GLYPHS = [..."0123456789±×÷=%σΔ"];
/** Particles closer than this are joined by a line. */
export const LINK = 120;
/** How far the pointer reaches. */
export const REACH = 180;

/** The effect was drawn with 90 glyphs and 25 beams on this many square pixels. */
const DRAWN_FOR = 1440 * 650;
/** How often per second a glyph changes when nobody points at it. */
const REWRITES = 1.2;
/** The longest step in seconds, so a tab that comes back from the background does not leap ahead. */
const LONGEST_STEP = 0.05;

const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);
const glyph = (random: () => number) => GLYPHS[Math.floor(random() * GLYPHS.length)];

export function createField(width: number, height: number, random: () => number = Math.random): Field {
  const scale = (width * height) / DRAWN_FOR;
  return {
    width,
    height,
    particles: Array.from({ length: clamp(Math.round(90 * scale), 12, 140) }, () => ({
      x: random() * width,
      y: random() * height,
      vy: 6 + random() * 24,
      glyph: glyph(random),
    })),
    beams: Array.from({ length: clamp(Math.round(25 * scale), 4, 36) }, () => ({
      x: random() * width,
      y: random() * height,
      length: 50 + random() * 100,
      speed: 180 + random() * 360,
      alpha: 0.3 + random() * 0.5,
    })),
  };
}

/**
 * The field for a window of a new size. A window that only changed height keeps what is on
 * screen: the glyphs sink into the new space, or wrap out of the lost one. A new width starts over.
 */
export function resizeField(field: Field, width: number, height: number, random: () => number = Math.random): Field {
  return width === field.width ? { ...field, height } : createField(width, height, random);
}

/** Moves the field on by `seconds`. The pointer is in the field's own coordinates. */
export function stepField(field: Field, seconds: number, pointer: Pointer | null, random: () => number = Math.random): void {
  const dt = Math.min(seconds, LONGEST_STEP);
  for (const beam of field.beams) {
    beam.y -= beam.speed * dt;
    if (beam.y + beam.length < 0) {
      beam.y = field.height + 100;
      beam.x = random() * field.width;
    }
  }
  for (const particle of field.particles) {
    particle.y += particle.vy * dt;
    if (particle.y > field.height + 20) {
      particle.y = -20;
      particle.x = random() * field.width;
    }
    const near = pointer !== null && Math.hypot(particle.x - pointer.x, particle.y - pointer.y) < REACH;
    if (near || random() < REWRITES * dt) particle.glyph = glyph(random);
  }
}
