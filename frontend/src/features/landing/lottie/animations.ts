// The three feature illustrations, drawn here instead of downloaded: reading a report,
// recomputing a number, and a calculation trace. Each loops in 5 s (150 frames at 30 fps),
// ends by fading back to its opening frame, and is fully drawn at STILL_FRAME.
import type { ResolvedTheme } from "@/lib/theme-script";
import { animation, circle, fill, fixed, group, hex, keyed, line, path, rect, stroke, trim, type LottieAnimation, type Prop, type Rgb } from "./build";

type Palette = { ink: Rgb; faint: Rgb; rule: Rgb; error: Rgb; ok: Rgb };

// Brand colors per theme, mirroring the tokens in app/globals.css (Lottie needs literal values).
// `rule` is a quiet outline, between --border-strong and --faint.
const DARK: Palette = {
  ink: hex("#e8dcc7"), // --primary
  faint: hex("#958d82"), // --faint
  rule: hex("#5c564e"),
  error: hex("#ff7e76"), // --sev-error
  ok: hex("#7fd497"), // --ok
};
const LIGHT: Palette = {
  ink: hex("#241f1a"),
  faint: hex("#635b52"),
  rule: hex("#a9a197"),
  error: hex("#b32228"),
  ok: hex("#0e6936"),
};

const SIZE = { width: 160, height: 120, frames: 150 };
const OUT = 132; // everything that was drawn starts fading here...
const GONE = 146; // ...and is gone here, so the loop restarts clean

/** The frame to show when nothing may move: the whole picture, before it fades. */
export const STILL_FRAME = 124;

/** Draws a stroke from 0 to 100% between two frames. */
const draw = (from: number, to: number): Prop =>
  keyed([
    { t: from, v: 0 },
    { t: to, v: 100 },
  ]);

/** Invisible until `from`, fully there at `to`, then fades with the rest of the loop. */
const appear = (from: number, to: number, peak = 100): Prop =>
  keyed([
    { t: 0, v: 0, hold: true },
    { t: from, v: 0 },
    { t: to, v: peak },
    { t: OUT, v: peak },
    { t: GONE, v: 0 },
  ]);

/** Fully there from the first frame (hidden by its trim), then fades with the rest of the loop. */
const untilOut: Prop = keyed([
  { t: 0, v: 100, hold: true },
  { t: OUT, v: 100 },
  { t: GONE, v: 0 },
]);

/** The three illustrations, drawn in one theme's colors. */
export function buildLottieSet({ ink: INK, faint: FAINT, rule: RULE, error: ERROR, ok: OK }: Palette) {
  /** Reading a report: lines are read top to bottom, the numbers light up, one gets flagged. */
  const readReport = (() => {
    const rows = [
      { y: 28, length: 44 },
      { y: 44, length: 52, number: true },
      { y: 60, length: 36 },
      { y: 76, length: 50, number: true, flagged: true },
      { y: 92, length: 30 },
    ];
    const left = 54;
    const scan = { from: 20, to: 96, top: 14, bottom: 98 };
    // The frame at which the scan bar passes a row.
    const passes = (y: number) => Math.round(scan.from + ((y - scan.top) / (scan.bottom - scan.top)) * (scan.to - scan.from));
    const flagged = rows.find((row) => row.flagged)!;

    return animation("LabLint: reading a report", SIZE, [
      { name: "page", shapes: [group([rect(44, 12, 72, 96, 8), stroke(RULE, 1.5)])] },
      {
        name: "text",
        shapes: rows.map((row, i) =>
          group([line(left, row.y, left + row.length, row.y), stroke(FAINT, 3, untilOut), trim(draw(6 + i * 9, 20 + i * 9))]),
        ),
      },
      {
        name: "numbers",
        shapes: rows
          .filter((row) => row.number)
          .map((row) =>
            group([
              line(left + row.length - 16, row.y, left + row.length, row.y),
              stroke(INK, 3, appear(passes(row.y) - 2, passes(row.y) + 6)),
            ]),
          ),
      },
      {
        name: "scan",
        shapes: [
          group([rect(44, 0, 72, 8), fill(INK, fixed(22))], {
            at: keyed([
              { t: scan.from, v: [0, scan.top] },
              { t: scan.to, v: [0, scan.bottom] },
            ]),
            opacity: keyed([
              { t: 0, v: 0, hold: true },
              { t: scan.from - 4, v: 0 },
              { t: scan.from + 4, v: 100 },
              { t: scan.to - 6, v: 100 },
              { t: scan.to + 2, v: 0 },
            ]),
          }),
        ],
      },
      {
        name: "flag",
        shapes: [
          group([
            rect(left + flagged.length - 20, flagged.y - 7, 24, 14, 4),
            stroke(ERROR, 1.5, appear(scan.to + 4, scan.to + 14)),
          ]),
        ],
      },
    ]);
  })();

  /** Recomputing: the engine's value grows past the written one, and the gap is marked. */
  const recompute = (() => {
    const left = 28;
    const written = { y: 44, end: 84 };
    const computed = { y: 78, end: 108 };
    return animation("LabLint: recomputing a number", SIZE, [
      {
        name: "tracks",
        shapes: [written, computed].map((row) => group([line(left, row.y, 132, row.y), stroke(RULE, 1.5)])),
      },
      { name: "written", shapes: [group([line(left, written.y, written.end, written.y), stroke(INK, 6)])] },
      {
        name: "computed",
        shapes: [group([line(left, computed.y, computed.end, computed.y), stroke(INK, 6, untilOut), trim(draw(16, 64))])],
      },
      {
        name: "guides",
        shapes: [written.end, computed.end].map((x) => group([line(x, 34, x, 88), stroke(FAINT, 1, appear(68, 78, 70))])),
      },
      {
        name: "gap",
        shapes: [
          group([line(written.end + 6, written.y, computed.end, written.y), stroke(ERROR, 6, appear(80, 92)), trim(draw(80, 94))]),
        ],
      },
      {
        name: "alert",
        shapes: [
          group([circle(0, 0, 7), line(0, -3.2, 0, 0.8), line(0, 3.4, 0, 3.5), stroke(ERROR, 1.6)], {
            at: fixed([145, written.y]),
            scale: keyed([
              { t: 0, v: [0, 0], hold: true },
              { t: 94, v: [0, 0] },
              { t: 106, v: [100, 100] },
            ]),
            opacity: appear(94, 100),
          }),
        ],
      },
    ]);
  })();

  /** A calculation trace: four steps written out one after another, the last one settles. */
  const trace = (() => {
    const x = 40;
    const steps = [
      { y: 22, length: 60 },
      { y: 48, length: 46 },
      { y: 74, length: 56 },
      { y: 100, length: 38 },
    ];
    const at = (i: number) => 8 + i * 26;
    const last = steps[steps.length - 1];
    const check = x + 44 + last.length; // just right of the last step's value
    return animation("LabLint: a calculation trace", SIZE, [
      {
        name: "rail",
        shapes: [
          group([line(x, steps[0].y, x, last.y), stroke(RULE, 1.5)]),
          group([line(x, steps[0].y, x, last.y), stroke(INK, 1.5, untilOut), trim(draw(at(0), at(3) + 4))]),
        ],
      },
      {
        name: "steps",
        shapes: steps.flatMap((step, i) => [
          group([line(x + 14, step.y, x + 14 + step.length, step.y), stroke(FAINT, 3, untilOut), trim(draw(at(i) + 4, at(i) + 18))]),
          // The value each step produces, set in the ink color like the mono figures in the app.
          group([
            line(x + 22 + step.length, step.y, x + 36 + step.length, step.y),
            stroke(INK, 3, appear(at(i) + 16, at(i) + 24)),
          ]),
        ]),
      },
      {
        name: "nodes",
        shapes: steps.map((step, i) => group([circle(x, step.y, 3.5), fill(INK, appear(at(i), at(i) + 8))])),
      },
      {
        name: "result",
        shapes: [
          group([circle(x, last.y, 7), stroke(OK, 1.6, appear(at(3) + 14, at(3) + 22))]),
          group([
            path([
              [check, last.y],
              [check + 3, last.y + 3],
              [check + 8, last.y - 4],
            ]),
            stroke(OK, 1.8, untilOut),
            trim(draw(at(3) + 20, at(3) + 30)),
          ]),
        ],
      },
    ]);
  })();

  return { readReport, recompute, trace };
}

export type FigureName = keyof ReturnType<typeof buildLottieSet>;

export const ANIMATIONS: Record<ResolvedTheme, Record<FigureName, LottieAnimation>> = {
  dark: buildLottieSet(DARK),
  light: buildLottieSet(LIGHT),
};

// The dark set under its old names.
export const { readReport, recompute, trace } = ANIMATIONS.dark;
