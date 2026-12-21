"use client";

import { AnimatePresence, motion } from "motion/react";
import { Calculator, ScanLine, SearchCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Segmented, type SegmentedOption } from "@/components/motion/segmented";
import { CHECKS, FINGERPRINTS, formatMeasured, formatStep } from "@/features/flags/format";
import { SEVERITY_ICON, SEVERITY_TEXT, SEVERITY_TINT, SeverityBadge } from "@/features/flags/severity";
import { StatusPill, issuesLabel, type PillState } from "@/features/run-status/status-pill";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { duration, ease, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { bandul, bandulLines, showcaseFilename, showcaseFlag, splitNumbers } from "./data";

type Preset = "scan" | "inspect" | "math";
const PRESETS: SegmentedOption<Preset>[] = [
  { value: "scan", label: "Scan report", icon: ScanLine },
  { value: "inspect", label: "Inspect a flag", icon: SearchCheck },
  { value: "math", label: "Show the math", icon: Calculator },
];

const SCAN_MS = 1600;

/** Hero centerpiece (docs/ui-ux.md 4.1): a real engine run on the synthetic pendulum report. */
export function HeroSandbox() {
  const reduced = useReducedMotion();
  const [preset, setPreset] = useState<Preset | null>(null);
  const [scanned, setScanned] = useState(false);
  const [scanning, setScanning] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => () => clearTimeout(timer.current), []);

  const scanMs = preset === "scan" ? SCAN_MS : SCAN_MS / 2;

  const run = (next: Preset) => {
    setPreset(next);
    clearTimeout(timer.current);
    if (next === "scan" || !scanned) {
      setScanned(false);
      setScanning(true);
      timer.current = setTimeout(
        () => {
          setScanning(false);
          setScanned(true);
        },
        reduced ? 0 : next === "scan" ? SCAN_MS : SCAN_MS / 2,
      );
    }
  };

  const pill: PillState = scanning
    ? { kind: "busy", label: "Scanning" }
    : scanned
      ? { kind: "issues", label: issuesLabel(bandul.flags.length) }
      : { kind: "idle", label: "Idle" };

  return (
    <div className="surface-raised min-w-0 rounded-3xl p-2">
      <div className="flex items-center justify-between gap-3 px-3 pt-2 pb-3">
        <div className="min-w-0">
          <p className="tabular truncate text-[0.8125rem] font-medium">{showcaseFilename}</p>
          <p className="text-xs text-faint">Example report, synthetic data</p>
        </div>
        <StatusPill state={pill} />
      </div>

      <Segmented options={PRESETS} value={preset} onChange={run} label="Try LabLint" className="block" />

      <div className="well relative mt-2 overflow-hidden rounded-2xl p-2">
        {scanning && !reduced && (
          <motion.div
            aria-hidden
            className="pointer-events-none absolute inset-x-0 top-0 z-10 h-12 bg-gradient-to-b from-transparent via-primary/14 to-transparent"
            initial={{ y: "-100%" }}
            animate={{ y: "720%" }}
            transition={{ duration: scanMs / 1000, ease: ease.sharp }}
          />
        )}
        <ol translate="no" className="text-[0.8125rem] leading-normal">
          {bandulLines.map((line, i) => {
            const flag = scanned ? line.flag : undefined;
            const Icon = flag ? SEVERITY_ICON[flag.severity] : null;
            const focus = scanned && (preset === "inspect" || preset === "math") && line.id === showcaseFlag.anchor.id;
            return (
              <li key={line.id} className="relative flex items-start gap-2 rounded-lg px-2 py-1">
                {/* Flag tint and focus ring are their own layers, so they fade in without repainting the text. */}
                <motion.span
                  aria-hidden
                  initial={false}
                  animate={{ opacity: flag ? 1 : 0 }}
                  transition={{ duration: duration.fast }}
                  className={cn("absolute inset-0 rounded-lg", line.flag && SEVERITY_TINT[line.flag.severity])}
                />
                <motion.span
                  aria-hidden
                  initial={false}
                  animate={{ opacity: focus ? 1 : 0 }}
                  transition={{ duration: duration.fast }}
                  className="absolute inset-0 rounded-lg ring-1 ring-ring/70 ring-inset"
                />
                <span className="relative mt-0.5 flex size-4 shrink-0 items-center justify-center">
                  <AnimatePresence>
                    {Icon && flag && (
                      <motion.span initial={{ scale: 0.4, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ opacity: 0 }} transition={spring.snappy}>
                        <Icon aria-label={flag.severity} className={cn("size-4", SEVERITY_TEXT[flag.severity])} />
                      </motion.span>
                    )}
                  </AnimatePresence>
                </span>
                <span className="relative">
                  {splitNumbers(line.text).map((part, j) =>
                    part.number ? (
                      <span key={j} className="tabular relative isolate inline-block px-0.5">
                        <motion.span
                          aria-hidden
                          initial={false}
                          animate={{ opacity: scanning || scanned ? 1 : 0 }}
                          transition={{ delay: scanning ? i * stagger.editorial * 2 : 0, duration: duration.fast }}
                          className="absolute inset-0 -z-10 rounded-[4px] bg-primary/16"
                        />
                        {part.text}
                      </span>
                    ) : (
                      <span key={j}>{part.text}</span>
                    ),
                  )}
                </span>
              </li>
            );
          })}
        </ol>
      </div>

      <div
        role="region"
        aria-label="Sandbox result"
        aria-live="polite"
        tabIndex={0}
        data-lenis-prevent
        className="well mt-2 h-60 overflow-y-auto rounded-2xl px-4 py-3"
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={scanned ? (preset ?? "idle") : scanning ? "scanning" : "idle"}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: duration.fast, ease: ease.editorial }}
          >
            <Detail preset={scanned ? preset : null} scanning={scanning} />
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}

function Detail({ preset, scanning }: { preset: Preset | null; scanning: boolean }) {
  const flag = showcaseFlag;
  if (scanning) return <p className="text-sm text-muted-foreground">Reading every number and recomputing it…</p>;
  if (preset === "scan") {
    return (
      <ul className="space-y-3 text-sm">
        {bandul.flags.map((f) => (
          <li key={f.id}>
            <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
              <SeverityBadge severity={f.severity} />
              <span className="tabular">{f.check}</span>
              <span className="text-muted-foreground">{CHECKS[f.check]}</span>
              {f.fingerprint && <span className="tabular ml-auto text-xs text-faint">{f.fingerprint.code}</span>}
            </span>
            <span className="tabular mt-1 block text-xs text-muted-foreground">
              {f.quantity}: {formatMeasured(f.reported)} → {formatMeasured(f.expected)}
            </span>
          </li>
        ))}
      </ul>
    );
  }
  if (preset === "inspect") {
    return (
      <div className="space-y-3 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={flag.severity} />
          <span>
            <span className="tabular">{flag.check}</span> {CHECKS[flag.check]}, {flag.quantity}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Value label="Reported" value={formatMeasured(flag.reported)} />
          <Value label="Expected" value={formatMeasured(flag.expected)} />
        </div>
        {flag.fingerprint?.code && (
          <p className="flex flex-wrap items-baseline gap-2">
            <span className="tabular rounded-md border border-sev-warning/40 px-1.5 py-0.5 text-xs text-sev-warning">{flag.fingerprint.code}</span>
            {FINGERPRINTS[flag.fingerprint.code]}
            <span className="text-xs text-faint">{flag.fingerprint.confidence}</span>
          </p>
        )}
        <p className="leading-relaxed text-muted-foreground">{flag.explanation}</p>
      </div>
    );
  }
  if (preset === "math") {
    return (
      <div className="space-y-3 text-xs">
        <ol className="space-y-1.5">
          {flag.trace.map((step, i) => {
            const { name, detail } = formatStep(step);
            return (
              <motion.li
                key={i}
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ ...spring.snappy, delay: i * stagger.editorial * 1.5 }}
                className="grid grid-cols-[1.25rem_1fr] gap-1"
              >
                <span className="tabular text-faint">{i + 1}.</span>
                <span>
                  <span className="font-medium">{name}</span> <span className="tabular text-muted-foreground">{detail}</span>
                </span>
              </motion.li>
            );
          })}
        </ol>
        <p className="tabular border-t border-border pt-3 text-sm">
          {formatMeasured(flag.reported)} reported → {formatMeasured(flag.expected)} expected
        </p>
      </div>
    );
  }
  return (
    <p className="text-sm leading-relaxed text-muted-foreground">
      Pick a preset above. This is the real engine output for a synthetic pendulum report with three planted mistakes.
    </p>
  );
}

function Value({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-surface-raised px-3 py-2">
      <div className="text-xs text-faint">{label}</div>
      <div className="tabular">{value}</div>
    </div>
  );
}
