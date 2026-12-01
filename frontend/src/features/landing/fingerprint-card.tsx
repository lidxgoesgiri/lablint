"use client";

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { FINGERPRINTS, formatMeasured } from "@/features/flags/format";
import { duration, ease, spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { allFlags } from "./data";

/** How the engine reproduces each mistake (PRD 10.4). */
const HOW: Record<string, string> = {
  "M-01": "For xⁿ, uses δx/x instead of n·δx/x.",
  "M-02": "Adds absolute uncertainties in a product or quotient.",
  "M-03": "Swaps σ and σ/√n.",
  "M-04": "Swaps the population (n) and sample (n − 1) formulas.",
  "M-05": "Off by 10^k from a unit prefix.",
  "M-06": "Rounds intermediate values before the end.",
  "M-07": "Writes u/f where u was expected.",
  "M-08": "Off by a factor of 100.",
  "M-09": "Uses the other propagation convention.",
  "M-10": "Uses (max − min) / 2 as the uncertainty.",
  "M-11": "Evaluates a trig function in the wrong angle unit.",
  "M-12": "Fits x against y instead of y against x.",
};

const CODES = Object.keys(FINGERPRINTS);

/** Bento card 3: the fingerprint catalog; hover or focus shows a real example where one exists. */
export function FingerprintCard() {
  const [active, setActive] = useState("M-01");
  const example = allFlags.find((f) => f.fingerprint?.code === active);
  return (
    <>
      <ul className="well grid grid-cols-4 gap-1 rounded-2xl p-2" aria-label="Fingerprints">
        {CODES.map((code) => (
          <li key={code}>
            <button
              type="button"
              aria-pressed={active === code}
              onMouseEnter={() => setActive(code)}
              onFocus={() => setActive(code)}
              onClick={() => setActive(code)}
              className={cn(
                "press tabular relative isolate h-9 w-full rounded-lg text-xs",
                active === code ? "text-foreground" : "text-muted-foreground",
              )}
            >
              {/* One highlight that springs from code to code and can be redirected mid-flight. */}
              {active === code && (
                <motion.span
                  layoutId="fingerprint-active"
                  transition={spring.snappy}
                  className="surface-raised absolute inset-0 -z-10 rounded-lg"
                />
              )}
              {code}
            </button>
          </li>
        ))}
      </ul>
      <div className="min-h-40 flex-1 px-4 pt-4 pb-3 text-sm" aria-live="polite">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={active}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: duration.fast, ease: ease.editorial }}
          >
            <p className="font-medium">
              <span className="tabular">{active}</span> {FINGERPRINTS[active]}
            </p>
            <p className="mt-1 text-muted-foreground">{HOW[active]}</p>
            {example?.reported && example.expected && (
              <p className="tabular mt-3 text-xs text-muted-foreground">
                Example report: {formatMeasured(example.reported)} written, {formatMeasured(example.expected)} expected
              </p>
            )}
          </motion.div>
        </AnimatePresence>
      </div>
    </>
  );
}
