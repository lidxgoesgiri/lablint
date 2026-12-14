import { useId } from "react";
import type { ClaimGraph, Flag, TraceStep } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { formatNumber, formatUnit } from "./format";
import { SEVERITY_TEXT } from "./severity";

/** Ticks at 1, 2 or 5 times a power of ten, about `count` of them, inside [min, max]. */
export function niceTicks(min: number, max: number, count: number): number[] {
  if (!(max > min) || count < 1) return [min];
  const raw = (max - min) / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const n = raw / power;
  const step = (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * power;
  const ticks: number[] = [];
  for (let k = Math.ceil(min / step - 1e-9); k * step <= max + step * 1e-9; k++) {
    ticks.push(Number((k * step).toPrecision(12)));
  }
  return ticks;
}

const isNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const stepOf = (flag: Flag, name: string): TraceStep | undefined => flag.trace.find((s) => s.step === name);
const unitText = (unit: string | null | undefined) => (unit ? ` ${formatUnit(unit)}` : "");
const short = (v: number) => String(Number(v.toPrecision(3)));

type Verdict = {
  label: "Reported" | "Recomputed";
  value: number;
  uncertainty: number;
  rule: string;
  /** Null where the engine had no finite number, such as a zero uncertainty on both sides. */
  statistic: number | null;
  result: string;
};
export type CompatibilityData = {
  reference: { name: string; value: number; uncertainty: number };
  rows: [Verdict, Verdict];
};

/** G-01 and G-02: the reference and the two verdicts, straight from the trace. */
export function compatibilityData(flag: Flag): CompatibilityData | null {
  const ref = stepOf(flag, "reference");
  if (!ref || !isNumber(ref.value) || !isNumber(ref.uncertainty)) return null;
  const rows: Verdict[] = [];
  for (const [step, label] of [
    ["with_reported", "Reported"],
    ["with_recomputed", "Recomputed"],
  ] as const) {
    const s = stepOf(flag, step);
    if (!s || !isNumber(s.value) || !isNumber(s.uncertainty)) return null;
    const statistic = isNumber(s.statistic) ? s.statistic : null;
    rows.push({ label, value: s.value, uncertainty: s.uncertainty, rule: String(s.rule), statistic, result: String(s.result) });
  }
  return { reference: { name: String(ref.name), value: ref.value, uncertainty: ref.uncertainty }, rows: [rows[0], rows[1]] };
}

type Line = { slope: number; intercept: number };
type Column = { name: string; unit: string | null; values: number[] };
export type RegressionData = {
  stat: string;
  x: Column;
  y: Column;
  /** Least-squares line of the two columns, in column units. */
  fit: Line;
  /** The line the reported number draws: a slope through the centre of the data, an intercept with the fit's slope. Null for r². */
  reported: Line | null;
  reportedLabel: string | null;
};

const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;

function leastSquares(xs: number[], ys: number[]): Line | null {
  const mx = mean(xs);
  const my = mean(ys);
  let sxx = 0;
  let sxy = 0;
  xs.forEach((x, i) => {
    sxx += (x - mx) ** 2;
    sxy += (x - mx) * (ys[i] - my);
  });
  if (sxx === 0) return null;
  const slope = sxy / sxx;
  return { slope, intercept: my - slope * mx };
}

/** F-01: the two columns from the claim graph, refit, and the line of the reported number. */
export function regressionData(flag: Flag, graph?: ClaimGraph): RegressionData | null {
  const fitStep = stepOf(flag, "fit");
  const result = stepOf(flag, "result");
  if (!graph || !fitStep || !result) return null;
  const column = (name: unknown): Column | null => {
    const q = graph.quantities.find((each) => each.name === name && each.kind === "data_column");
    return q?.values ? { name: q.name, unit: q.unit, values: q.values } : null;
  };
  const x = column(fitStep.x);
  const y = column(fitStep.y);
  if (!x || !y || x.values.length !== y.values.length || x.values.length < 2) return null;
  if (![...x.values, ...y.values].every(isNumber)) return null;
  const fit = leastSquares(x.values, y.values);
  if (!fit) return null;

  const stat = String(result.stat);
  const own = stat === "slope" ? fit.slope : stat === "intercept" ? fit.intercept : null;
  const span = (v: number[]) => Math.max(...v) - Math.min(...v);
  const scale = stat === "slope" ? span(y.values) / span(x.values) : Math.max(...y.values.map(Math.abs));
  const claimed = flag.reported?.value;
  let reported: Line | null = null;
  // The trace gives the refit number in the claim's unit; its ratio to the refit here converts
  // the reported number back to column units.
  if (own !== null && isNumber(claimed) && isNumber(result.value) && Math.abs(own) > 1e-9 * scale) {
    const factor = result.value / own;
    if (factor > 0) {
      reported =
        stat === "slope"
          ? // Every least-squares line, the one with swapped axes too, goes through the centre of the data.
            { slope: claimed / factor, intercept: mean(y.values) - (claimed / factor) * mean(x.values) }
          : { slope: fit.slope, intercept: claimed / factor };
    }
  }
  return { stat, x, y, fit, reported, reportedLabel: reported ? `Reported ${stat}` : null };
}

/** A chart for the flags whose numbers read better as a picture; nothing for the rest. */
export function FlagVisual({ flag, graph }: { flag: Flag; graph?: ClaimGraph }) {
  if (flag.check === "G-01" || flag.check === "G-02") {
    const data = compatibilityData(flag);
    return data ? <CompatibilityPlot flag={flag} data={data} /> : null;
  }
  if (flag.check === "F-01") {
    const data = regressionData(flag, graph);
    return data ? <RegressionPlot flag={flag} data={data} /> : null;
  }
  return null;
}

const W = 320;
const TICK = "text-[10px]";

function Figure({ title, caption, children }: { title: string; caption: React.ReactNode; children: React.ReactNode }) {
  return (
    <section aria-label={title}>
      <p className="mb-1.5 text-xs font-medium text-faint">{title}</p>
      <figure className="well rounded-xl p-3">
        {/* Numbers and units stay as they are when a browser translates the page. */}
        <div translate="no">{children}</div>
        <figcaption className="mt-2 text-xs leading-relaxed text-muted-foreground">{caption}</figcaption>
      </figure>
    </section>
  );
}

function statLabel(v: Verdict): string {
  if (v.statistic === null) return v.rule === "z_score" ? "z = ∞" : "ratio = ∞";
  return v.rule === "z_score" ? `z = ${short(v.statistic)}` : `ratio = ${short(v.statistic)}`;
}

function CompatibilityPlot({ flag, data }: { flag: Flag; data: CompatibilityData }) {
  const { reference: ref, rows } = data;
  const unit = unitText(flag.reported?.unit ?? flag.expected?.unit);
  const left = 96;
  const right = W - 14;
  const top = 24;
  const rowY = [top + 18, top + 52];
  const axisY = rowY[1] + 22;
  const H = axisY + 22;

  const lo = Math.min(ref.value - ref.uncertainty, ...rows.map((r) => r.value - r.uncertainty));
  const hi = Math.max(ref.value + ref.uncertainty, ...rows.map((r) => r.value + r.uncertainty));
  const pad = (hi - lo) * 0.08 || Math.abs(hi) * 0.01 || 1;
  const [d0, d1] = [lo - pad, hi + pad];
  const sx = (v: number) => left + ((v - d0) / (d1 - d0)) * (right - left);
  const refX = sx(ref.value);
  const recomputed = rows[1];

  const label =
    `${flag.quantity ?? "Value"} against ${ref.name} = ${formatNumber(ref.value)}${unit}. ` +
    rows
      .map((r) => `${r.label} ${formatNumber(r.value)} ± ${formatNumber(r.uncertainty)}${unit}, ${statLabel(r)} (${r.result})`)
      .join(". ") +
    ".";
  const caption =
    recomputed.rule === "z_score" ? (
      <>
        Each bar is a value ± its uncertainty; the dashed line is {ref.name}. z counts the combined uncertainties between a
        value and {ref.name}: the recomputed {statLabel(recomputed)} reads as {recomputed.result}.
      </>
    ) : (
      <>
        Each bar is a value ± its uncertainty; the dashed line is {ref.name}. The ratio compares the gap to {ref.name} with
        the summed uncertainties: the recomputed {statLabel(recomputed)} reads as {recomputed.result}.
      </>
    );

  return (
    <Figure title="Compared with the reference" caption={caption}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} className="block h-auto w-full">
        <g className="text-faint">
          {niceTicks(d0, d1, 4).map((t) => (
            <g key={t}>
              <line x1={sx(t)} x2={sx(t)} y1={top} y2={axisY} stroke="currentColor" strokeOpacity={0.12} />
              <text x={sx(t)} y={axisY + 14} textAnchor="middle" fill="currentColor" className={cn("tabular", TICK)}>
                {formatNumber(t)}
              </text>
            </g>
          ))}
          <line x1={left} x2={right} y1={axisY} y2={axisY} stroke="currentColor" strokeOpacity={0.4} />
          <text x={left - 10} y={axisY + 14} textAnchor="end" fill="currentColor" className={TICK}>
            {unit.trim()}
          </text>
          {ref.uncertainty > 0 && (
            <rect
              x={sx(ref.value - ref.uncertainty)}
              width={sx(ref.value + ref.uncertainty) - sx(ref.value - ref.uncertainty)}
              y={top}
              height={axisY - top}
              fill="currentColor"
              fillOpacity={0.15}
            />
          )}
          <line x1={refX} x2={refX} y1={top} y2={axisY} stroke="currentColor" strokeWidth={1.5} strokeDasharray="4 4" />
          <text
            x={Math.min(Math.max(refX, left + 36), right - 36)}
            y={top - 8}
            textAnchor="middle"
            fill="currentColor"
            className={cn("tabular", TICK)}
          >
            {ref.name} = {formatNumber(ref.value)}
          </text>
        </g>
        {rows.map((r, i) => {
          const y = rowY[i];
          const [a, b] = [sx(r.value - r.uncertainty), sx(r.value + r.uncertainty)];
          return (
            <g key={r.label}>
              <text x={left - 10} y={y - 1} textAnchor="end" className="fill-muted-foreground text-[11px]">
                {r.label}
              </text>
              <text x={left - 10} y={y + 12} textAnchor="end" className={cn("tabular fill-faint", TICK)}>
                {statLabel(r)}
              </text>
              <g className={i === 0 ? SEVERITY_TEXT[flag.severity] : "text-primary"}>
                <line x1={a} x2={b} y1={y} y2={y} stroke="currentColor" strokeWidth={2} strokeLinecap="round" />
                {r.uncertainty > 0 && (
                  <>
                    <line x1={a} x2={a} y1={y - 5} y2={y + 5} stroke="currentColor" strokeWidth={2} strokeLinecap="round" />
                    <line x1={b} x2={b} y1={y - 5} y2={y + 5} stroke="currentColor" strokeWidth={2} strokeLinecap="round" />
                  </>
                )}
                <circle cx={sx(r.value)} cy={y} r={4.5} fill="currentColor" stroke="var(--well)" strokeWidth={2}>
                  <title>{`${r.label}: ${formatNumber(r.value)} ± ${formatNumber(r.uncertainty)}${unit}, ${statLabel(r)} (${r.result})`}</title>
                </circle>
              </g>
            </g>
          );
        })}
      </svg>
    </Figure>
  );
}

function RegressionPlot({ flag, data }: { flag: Flag; data: RegressionData }) {
  const clip = `fit-clip-${useId().replace(/[^\w-]/g, "")}`;
  const { x, y, fit, reported } = data;
  const left = 52;
  const right = W - 14;
  const top = 26;
  const bottom = 186;
  const H = bottom + 34;

  const padded = (lo: number, hi: number, by: number): [number, number] => {
    const pad = (hi - lo) * by || Math.abs(hi) * 0.05 || 1;
    return [lo - pad, hi + pad];
  };
  const at = (l: Line, v: number) => l.slope * v + l.intercept;
  const [x0, x1] = padded(Math.min(...x.values), Math.max(...x.values), 0.06);
  const base = [...y.values, at(fit, x0), at(fit, x1)];
  let lo = Math.min(...base);
  let hi = Math.max(...base);
  const ends = reported ? [at(reported, x0), at(reported, x1)] : [];
  // Widen the view to the reported line unless the data would shrink to under a third of it.
  const wideLo = Math.min(lo, ...ends);
  const wideHi = Math.max(hi, ...ends);
  if (wideHi - wideLo <= 3 * (hi - lo || 1)) [lo, hi] = [wideLo, wideHi];
  const [y0, y1] = padded(lo, hi, 0.08);
  const offChart = ends.length > 0 && (ends.every((v) => v < y0) || ends.every((v) => v > y1));

  const sx = (v: number) => left + ((v - x0) / (x1 - x0)) * (right - left);
  const sy = (v: number) => bottom - ((v - y0) / (y1 - y0)) * (bottom - top);
  const xu = unitText(x.unit);
  const yu = unitText(y.unit);
  const slopeUnit = x.unit && y.unit ? ` ${formatUnit(y.unit)}/${formatUnit(x.unit)}` : "";
  const describe = (l: Line) => `slope ${formatNumber(l.slope)}${slopeUnit}, intercept ${formatNumber(l.intercept)}${yu}`;
  const label =
    `${y.name} against ${x.name}: ${x.values.length} data points. Recomputed fit: ${describe(fit)}.` +
    (reported ? ` ${data.reportedLabel} line: ${describe(reported)}.` : "");
  const caption = reported ? (
    <>
      Solid: the least-squares line through the table&apos;s points. Dashed: the line your {data.stat} draws once its unit is
      applied, {data.stat === "slope" ? "through the centre of the data" : "with the fit's slope"}.
      {offChart && " It runs outside this view."}
    </>
  ) : (
    <>Solid: the least-squares line through the table&apos;s points. Your {data.stat} is compared with the one of this fit.</>
  );

  return (
    <Figure title="Compared with the data" caption={caption}>
      <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        <li className="flex items-center gap-1.5">
          <span aria-hidden className="size-2 rounded-full bg-foreground" />
          Data
        </li>
        <li className="flex items-center gap-1.5">
          <span aria-hidden className="w-5 border-t-2 border-primary" />
          Recomputed fit
        </li>
        {reported && (
          <li className="flex items-center gap-1.5">
            <span aria-hidden className={cn("w-5 border-t-2 border-dashed border-current", SEVERITY_TEXT[flag.severity])} />
            {data.reportedLabel}
          </li>
        )}
      </ul>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} className="block h-auto w-full">
        <defs>
          <clipPath id={clip}>
            <rect x={left} y={top} width={right - left} height={bottom - top} />
          </clipPath>
        </defs>
        <g className="text-faint">
          {niceTicks(y0, y1, 4).map((t) => (
            <g key={`y${t}`}>
              <line x1={left} x2={right} y1={sy(t)} y2={sy(t)} stroke="currentColor" strokeOpacity={0.12} />
              <text x={left - 6} y={sy(t) + 3.5} textAnchor="end" fill="currentColor" className={cn("tabular", TICK)}>
                {formatNumber(t)}
              </text>
            </g>
          ))}
          {niceTicks(x0, x1, 6).map((t) => (
            <text key={`x${t}`} x={sx(t)} y={bottom + 14} textAnchor="middle" fill="currentColor" className={cn("tabular", TICK)}>
              {formatNumber(t)}
            </text>
          ))}
          <line x1={left} x2={right} y1={bottom} y2={bottom} stroke="currentColor" strokeOpacity={0.4} />
          <text x={left} y={top - 10} fill="currentColor" className={TICK}>
            {y.name}
            {y.unit ? ` (${formatUnit(y.unit)})` : ""}
          </text>
          <text x={right} y={H - 4} textAnchor="end" fill="currentColor" className={TICK}>
            {x.name}
            {x.unit ? ` (${formatUnit(x.unit)})` : ""}
          </text>
        </g>
        <g clipPath={`url(#${clip})`}>
          <line
            x1={sx(x0)}
            x2={sx(x1)}
            y1={sy(at(fit, x0))}
            y2={sy(at(fit, x1))}
            className="text-primary"
            stroke="currentColor"
            strokeWidth={2}
          />
          {reported && (
            <line
              x1={sx(x0)}
              x2={sx(x1)}
              y1={sy(at(reported, x0))}
              y2={sy(at(reported, x1))}
              className={SEVERITY_TEXT[flag.severity]}
              stroke="currentColor"
              strokeWidth={2}
              strokeDasharray="6 5"
            />
          )}
        </g>
        <g className="text-foreground">
          {x.values.map((xv, i) => (
            <circle key={i} cx={sx(xv)} cy={sy(y.values[i])} r={4} fill="currentColor" stroke="var(--well)" strokeWidth={1.5}>
              <title>{`${x.name} = ${formatNumber(xv)}${xu}, ${y.name} = ${formatNumber(y.values[i])}${yu}`}</title>
            </circle>
          ))}
        </g>
      </svg>
    </Figure>
  );
}
