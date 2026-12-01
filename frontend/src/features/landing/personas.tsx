"use client";

import { AnimatePresence, motion } from "motion/react";
import { useRef, useState } from "react";
import { duration, ease, spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

// Personas from PRD 5, limited to what this version actually does.
const PERSONAS = [
  {
    id: "student",
    label: "Student",
    title: "Check before you hand it in",
    points: [
      "Upload the report and the raw data, then confirm what was read.",
      "See which numbers are wrong, the value LabLint expected, and the step where it diverges.",
      "Fix the report yourself. LabLint explains; it never rewrites.",
    ],
  },
  {
    id: "ta",
    label: "Teaching assistant",
    title: "Stop recomputing by hand",
    points: [
      "Open a student's run link and see each wrong number with its calculation trace.",
      "Copy the trace into your feedback instead of writing it out.",
      "The same checks run on every report, so grading stays consistent.",
    ],
  },
  {
    id: "lecturer",
    label: "Lecturer",
    title: "Know which concept to reteach",
    points: [
      "Error fingerprints name the mistake behind a number, such as a dropped power factor in T².",
      "Course conventions (propagation method, significant figures, agreement test) live in a profile.",
      "Lab profiles set details such as stopwatch resolution.",
    ],
  },
];

/** Section 7 (docs/ui-ux.md 4.7): who LabLint is for, with a sliding segmented toggle. */
export function Personas() {
  const [active, setActive] = useState(PERSONAS[0].id);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const index = PERSONAS.findIndex((p) => p.id === active);
  const persona = PERSONAS[index];

  const onKey = (e: React.KeyboardEvent) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const next = (index + step + PERSONAS.length) % PERSONAS.length;
    setActive(PERSONAS[next].id);
    tabs.current[next]?.focus();
  };

  return (
    <section aria-labelledby="personas-title" className="py-24">
      <div className="mx-auto max-w-4xl px-4 text-center">
        <h2 id="personas-title" className="text-3xl font-semibold tracking-tight sm:text-4xl">
          Who it is for
        </h2>
        <div role="tablist" aria-label="Persona" onKeyDown={onKey} className="mx-auto mt-8 inline-flex rounded-full border border-border bg-card p-1">
          {PERSONAS.map((p, i) => (
            <button
              key={p.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              type="button"
              role="tab"
              id={`persona-tab-${p.id}`}
              aria-selected={active === p.id}
              aria-controls="persona-panel"
              tabIndex={active === p.id ? 0 : -1}
              onClick={() => setActive(p.id)}
              className={cn(
                "relative rounded-full px-4 py-1.5 text-sm transition-colors duration-(--dur-instant)",
                active === p.id ? "text-primary-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {active === p.id && (
                <motion.span layoutId="persona-pill" transition={spring.snappy} className="absolute inset-0 rounded-full bg-primary" />
              )}
              <span className="relative">{p.label}</span>
            </button>
          ))}
        </div>
        <div
          id="persona-panel"
          role="tabpanel"
          aria-labelledby={`persona-tab-${persona.id}`}
          className="mx-auto mt-8 min-h-56 max-w-2xl text-left"
        >
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={persona.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: duration.fast, ease: ease.editorial }}
              className="rounded-2xl border border-border bg-card p-6"
            >
              <h3 className="text-xl font-medium">{persona.title}</h3>
              <ul className="mt-4 space-y-2 text-muted-foreground">
                {persona.points.map((pt) => (
                  <li key={pt} className="flex gap-2">
                    <span aria-hidden className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" />
                    {pt}
                  </li>
                ))}
              </ul>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </section>
  );
}
