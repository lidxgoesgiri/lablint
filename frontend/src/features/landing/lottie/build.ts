// A small builder for hand-authored Lottie (Bodymovin) animations. It covers only what the
// LabLint illustrations use: shape layers with paths, rectangles, ellipses, strokes, fills and
// trim paths. No images, text layers or expressions, so the light player (no eval) can draw them.

export type Rgb = [number, number, number];
export type Prop = { a: 0 | 1; k: unknown };
export type Shape = Record<string, unknown>;
export type Layer = Record<string, unknown>;
export type LottieAnimation = {
  v: string;
  nm: string;
  fr: number;
  ip: number;
  op: number;
  w: number;
  h: number;
  ddd: 0;
  assets: [];
  layers: Layer[];
};

// ease-out close to `ease.editorial` in lib/motion-tokens.ts
const EASE = { i: { x: [0.22], y: [1] }, o: { x: [0.36], y: [0] } };

export const hex = (value: string): Rgb => [1, 3, 5].map((i) => parseInt(value.slice(i, i + 2), 16) / 255) as Rgb;

/** A value that never changes. */
export const fixed = (value: number | number[]): Prop => ({ a: 0, k: value });

/** A value that moves between keyframes (`t` in frames). `hold` jumps instead of easing. */
export function keyed(keys: { t: number; v: number | number[]; hold?: boolean }[]): Prop {
  return {
    a: 1,
    k: keys.map((key, i) => {
      const s = Array.isArray(key.v) ? key.v : [key.v];
      if (i === keys.length - 1) return { t: key.t, s };
      return key.hold ? { t: key.t, s, h: 1 } : { t: key.t, s, ...EASE };
    }),
  };
}

/** A polyline through the points (straight segments, so every tangent is zero). */
export const path = (points: [number, number][], closed = false): Shape => ({
  ty: "sh",
  ks: { a: 0, k: { c: closed, v: points, i: points.map(() => [0, 0]), o: points.map(() => [0, 0]) } },
});

export const line = (x1: number, y1: number, x2: number, y2: number): Shape =>
  path([
    [x1, y1],
    [x2, y2],
  ]);

export const rect = (x: number, y: number, w: number, h: number, radius = 0): Shape => ({
  ty: "rc",
  d: 1,
  p: fixed([x + w / 2, y + h / 2]),
  s: fixed([w, h]),
  r: fixed(radius),
});

export const circle = (cx: number, cy: number, r: number): Shape => ({
  ty: "el",
  d: 1,
  p: fixed([cx, cy]),
  s: fixed([r * 2, r * 2]),
});

export const stroke = (color: Rgb, width = 2, opacity: Prop = fixed(100)): Shape => ({
  ty: "st",
  c: fixed([...color, 1]),
  o: opacity,
  w: fixed(width),
  lc: 2,
  lj: 2,
});

export const fill = (color: Rgb, opacity: Prop = fixed(100)): Shape => ({
  ty: "fl",
  c: fixed([...color, 1]),
  o: opacity,
  r: 1,
});

/** Draws only part of the paths before it in the group; `end` and `start` are percentages. */
export const trim = (end: Prop, start: Prop = fixed(0)): Shape => ({ ty: "tm", s: start, e: end, o: fixed(0), m: 1 });

/** Groups shapes with their paint. `at` moves the group, `scale` scales it around its own origin. */
export function group(items: Shape[], transform: { at?: Prop; scale?: Prop; opacity?: Prop } = {}): Shape {
  return {
    ty: "gr",
    it: [
      ...items,
      {
        ty: "tr",
        p: transform.at ?? fixed([0, 0]),
        a: fixed([0, 0]),
        s: transform.scale ?? fixed([100, 100]),
        r: fixed(0),
        o: transform.opacity ?? fixed(100),
        sk: fixed(0),
        sa: fixed(0),
      },
    ],
  };
}

/** Builds the animation. Layers are given back to front; shapes use composition coordinates. */
export function animation(
  name: string,
  size: { width: number; height: number; frames: number; fps?: number },
  layers: { name: string; shapes: Shape[]; opacity?: Prop }[],
): LottieAnimation {
  return {
    v: "5.7.4",
    nm: name,
    fr: size.fps ?? 30,
    ip: 0,
    op: size.frames,
    w: size.width,
    h: size.height,
    ddd: 0,
    assets: [],
    // Lottie lists the top layer first.
    layers: layers
      .map((layer, index) => ({
        ddd: 0,
        ind: index + 1,
        ty: 4,
        nm: layer.name,
        sr: 1,
        ks: {
          o: layer.opacity ?? fixed(100),
          r: fixed(0),
          p: fixed([0, 0, 0]),
          a: fixed([0, 0, 0]),
          s: fixed([100, 100, 100]),
        },
        ao: 0,
        shapes: layer.shapes,
        ip: 0,
        op: size.frames,
        st: 0,
        bm: 0,
      }))
      .reverse(),
  };
}
