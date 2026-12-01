"use client";

import { AnimatePresence, motion } from "motion/react";
import { Calculator, ScanLine, SearchCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CHECKS, FINGERPRINTS, formatMeasured, formatStep } from "@/features/flags/format";
import { SEVERITY_ICON, SEVERITY_TEXT, SeverityBadge } from "@/features/flags/severity";
import { StatusPill, issuesLabel, type PillState } from "@/features/run-status/status-pill";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { duration, ease, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { bandul, bandulLines, showcaseFlag, splitNumbers } from "./data";

type Preset = "scan" | "inspect" | "math";
const PRESETS: { id: Preset; label: string; icon: typeof ScanLine }[] = [
  { id: "scan", label: "Scan report", icon: ScanLine },
  { id: "inspect", label: "Inspect a flag", icon: SearchCheck },
  { id: "math", label: "Show the math", icon: Calculator },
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
    <div className="relative rounded-2xl border border-border bg-card/80 shadow-2xl shadow-black/40 backdrop-blur-sm">
      <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium">{bandul.document.source.filename}</p>
          <p className="text-xs text-muted-foreground">Example report · synthetic data</p>
        </div>
        <StatusPill state={pill} />
      </div>

      <div role="group" aria-label="Try LabLint" className="flex flex-wrap gap-2 border-b border-border px-4 py-3">
        {PRESETS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            aria-pressed={preset === id}
            onClick={() => run(id)}
            className={cn(
              "relative inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs transition-colors duration-(--dur-instant)",
              preset === id ? "text-primary-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {preset === id && (
              <motion.span layoutId="sandbox-preset" transition={spring.snappy} className="absolute inset-0 rounded-full bg-primary" />
            )}
            <Icon aria-hidden className="relative size-3.5" />
            <span className="relative">{label}</span>
          </button>
        ))}
      </div>

      <div className="relative overflow-hidden px-4 py-3">
        {scanning && !reduced && (
          <motion.div
            aria-hidden
            className="pointer-events-none absolute inset-x-0 top-0 h-10 bg-gradient-to-b from-transparent via-primary/20 to-transparent"
            initial={{ y: "-100%" }}
            animate={{ y: "900%" }}
            transition={{ duration: (preset === "scan" ? SCAN_MS : SCAN_MS / 2) / 1000, ease: ease.sharp }}
          />
        )}
        <ol className="space-y-1 text-[13px] leading-snug">
          {bandulLines.map((line, i) => {
            const flagged = scanned && line.flag;
            const Icon = flagged ? SEVERITY_ICON[line.flag!.severity] : null;
            const focus = preset === "inspect" || preset === "math" ? line.id === showcaseFlag.anchor.id : false;
            return (
              <li
                key={line.id}
                className={cn(
                  "flex items-start gap-1.5 rounded-sm border-l-2 px-2 py-0.5 transition-colors duration-(--dur-fast)",
                  flagged ? "border-l-sev-error bg-sev-error/10" : "border-l-transparent",
                  focus && "ring-1 ring-ring",
                )}
              >
                {Icon ? (
                  <Icon aria-label={line.flag!.severity} className={cn("mt-0.5 size-3.5 shrink-0", SEVERITY_TEXT[line.flag!.severity])} />
                ) : (
                  <span aria-hidden className="size-3.5 shrink-0" />
                )}
                <span>
                  {splitNumbers(line.text).map((part, j) =>
                    part.number ? (
                      <motion.span
                        key={j}
                        className="tabular rounded-[3px]"
                        animate={
                          scanning || scanned
                            ? { backgroundColor: "color-mix(in oklch, var(--primary) 22%, transparent)" }
                            : { backgroundColor: "rgba(0,0,0,0)" }
                        }
                        transition={{ delay: scanning ? i * stagger.editorial * 2 : 0, duration: duration.fast }}
                      >
                        {part.text}
                      </motion.span>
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

      <div className="h-64 overflow-y-auto border-t border-border px-4 py-3" data-lenis-prevent aria-live="polite">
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
      <ul className="space-y-2 text-sm">
        {bandul.flags.map((f) => (
          <li key={f.id} className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={f.severity} />
            <span className="tabular">{f.check}</span>
            <span className="text-muted-foreground">{CHECKS[f.check]}</span>
            {f.fingerprint && <span className="tabular text-xs text-muted-foreground">· {f.fingerprint.code}</span>}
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
          <span className="tabular">{flag.check}</span> {CHECKS[flag.check]} · {flag.quantity}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Value label="Reported" value={formatMeasured(flag.reported)} />
          <Value label="Expected" value={formatMeasured(flag.expected)} />
        </div>
        {flag.fingerprint && (
          <p className="flex flex-wrap items-baseline gap-2">
            <span className="tabular rounded border border-sev-warning/40 px-1.5 py-0.5 text-xs text-sev-warning">{flag.fingerprint.code}</span>
            {FINGERPRINTS[flag.fingerprint.code]}
            <span className="text-xs text-muted-foreground">({flag.fingerprint.confidence})</span>
          </p>
        )}
        <p className="text-muted-foreground">{flag.explanation}</p>
      </div>
    );
  }
  if (preset === "math") {
    return (
      <div className="space-y-2 text-xs">
        <ol className="space-y-1">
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
                <span className="tabular text-muted-foreground">{i + 1}.</span>
                <span>
                  <span className="font-medium">{name}</span> <span className="tabular text-muted-foreground">{detail}</span>
                </span>
              </motion.li>
            );
          })}
        </ol>
        <p className="tabular border-t border-border pt-2 text-sm">
          {formatMeasured(flag.reported)} reported → {formatMeasured(flag.expected)} expected
        </p>
      </div>
    );
  }
  return (
    <p className="text-sm text-muted-foreground">
      Pick a preset. This is the real engine output for a synthetic pendulum report with three planted mistakes.
    </p>
  );
}

function Value({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border px-2 py-1.5">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="tabular">{value}</div>
    </div>
  );
}
