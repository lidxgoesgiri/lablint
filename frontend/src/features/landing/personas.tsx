"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";
import { ReadAlong } from "@/components/motion/read-along";
import { Segmented, type SegmentedOption } from "@/components/motion/segmented";
import { buttonVariants } from "@/components/ui/button";
import { useScrub } from "@/hooks/use-scrub";
import { duration, ease } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

type PersonaId = "student" | "ta" | "lecturer";

// Personas from PRD 5, limited to what this version actually does.
const PERSONAS: (SegmentedOption<PersonaId> & { title: string; points: string[]; link?: { href: string; label: string } })[] = [
  {
    value: "student",
    label: "Student",
    title: "Check before you hand it in",
    points: [
      "Upload the report and the raw data, then confirm what was read.",
      "See which numbers are wrong, the value LabLint expected, and the step where it diverges.",
      "Fix the report yourself. LabLint explains; it never rewrites.",
    ],
  },
  {
    value: "ta",
    label: "Teaching assistant",
    title: "Stop recomputing by hand",
    points: [
      "Open a student’s run link and see each wrong number with its calculation trace.",
      "Copy the trace into your feedback instead of writing it out.",
      "The same checks run on every report, so grading stays consistent.",
    ],
    // The one persona with a link: with it this panel still fits the height the panel reserves.
    link: { href: "/batches/demo", label: "See a class dashboard on sample data" },
  },
  {
    value: "lecturer",
    label: "Lecturer",
    title: "Know which concept to reteach",
    points: [
      "Error fingerprints name the mistake behind a number, such as a dropped power factor in T².",
      "Course conventions (propagation method, significant figures, agreement test) live in a profile.",
      "Lab profiles set details such as stopwatch resolution.",
    ],
  },
];

/**
 * Section 7 (docs/ui-ux.md 4.7): who LabLint is for, with a sliding segmented toggle. The panel
 * rises a little into place with the scroll; switching persona is a separate, timed transition.
 */
export function Personas() {
  const [active, setActive] = useState<PersonaId>("student");
  const persona = PERSONAS.find((p) => p.value === active) ?? PERSONAS[0];
  const ref = useScrub<HTMLDivElement>(({ gsap, root, scrub, travel }) => {
    gsap.fromTo(
      "[data-reveal]",
      { y: travel(40) },
      { y: 0, ease: "none", scrollTrigger: { trigger: root, start: "top 75%", end: "top 35%", scrub } },
    );
  });

  return (
    <section aria-labelledby="personas-title" className="py-24 md:py-36">
      <div ref={ref} className="mx-auto max-w-3xl px-4 text-center sm:px-6">
        <ReadAlong id="personas-title" text="Who it is for" />
        <Segmented
          variant="tabs"
          options={PERSONAS}
          value={active}
          onChange={setActive}
          label="Persona"
          panelId="persona-panel"
          tabId={(v) => `persona-tab-${v}`}
          className="mt-10 max-w-full"
        />
        <div
          id="persona-panel"
          data-reveal
          role="tabpanel"
          aria-labelledby={`persona-tab-${persona.value}`}
          className="mx-auto mt-6 min-h-72 max-w-2xl text-left"
        >
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={persona.value}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: duration.fast, ease: ease.editorial }}
              className="surface rounded-3xl p-7 sm:p-8"
            >
              <h3 className="text-2xl">{persona.title}</h3>
              <ul className="mt-5 space-y-3 leading-relaxed text-muted-foreground">
                {persona.points.map((pt) => (
                  <li key={pt} className="flex gap-3">
                    <span aria-hidden className="mt-[0.7em] size-1.5 shrink-0 rounded-full bg-primary/70" />
                    {pt}
                  </li>
                ))}
              </ul>
              {persona.link && (
                <Link href={persona.link.href} className={cn(buttonVariants({ variant: "outline" }), "mt-7")}>
                  {persona.link.label}
                </Link>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </section>
  );
}
