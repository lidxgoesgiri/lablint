"use client";

import { useState } from "react";
import { ReadAlong } from "@/components/motion/read-along";
import { cn } from "@/lib/utils";

type Node = { id: string; title: string; tech: string; text: string; x: number; y: number };

// Real components and external dependencies (hackathon rules 6.7). Positions are % of the map.
const NODES: Node[] = [
  { id: "inputs", title: "Your files", tech: "DOCX · PDF · XLSX · CSV", text: "PDFs need a text layer. No OCR and no handwriting.", x: 14, y: 22 },
  { id: "ingestion", title: "Ingestion", tech: "python-docx · pdfplumber · openpyxl", text: "Turns each file into a document model with stable anchors. Files are deleted within 24\u00a0hours.", x: 14, y: 78 },
  { id: "llm", title: "AI extraction", tech: "Free models via OpenRouter", text: "Reads quantities, formulas, claims and statements as JSON. It has no tools and never judges a number. Free providers may keep what they receive.", x: 50, y: 10 },
  { id: "engine", title: "Check engine", tech: "Python · SymPy · pint · SciPy", text: "Recomputes statistics, propagation, units, rounding, fits and conclusions. Pure, deterministic, unit tested.", x: 86, y: 22 },
  { id: "explain", title: "Explanations", tech: "Templates, no AI", text: "Each explanation is filled from the calculation trace, so it cannot mention a number the engine did not compute.", x: 86, y: 78 },
  { id: "web", title: "Web app", tech: "Next.js · FastAPI · PostgreSQL", text: "Upload, confirm what was read, and read the flags. No account needed; runs live at an unguessable link.", x: 50, y: 90 },
];

/** Section 6 (docs/ui-ux.md 4.6): components and dependencies around LabLint. */
export function HowItWorks() {
  const [active, setActive] = useState<string | null>(null);
  const current = NODES.find((n) => n.id === active);
  return (
    <section aria-labelledby="deps-title" className="py-24 md:py-36">
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <ReadAlong id="deps-title" className="max-w-2xl" text="What LabLint is made of" />
        <p className="type-lead mt-4 max-w-xl text-muted-foreground">
          Every part it depends on, including the external AI model.
        </p>

        <div className="relative mt-12 hidden aspect-[2/1] w-full md:block" onMouseLeave={() => setActive(null)}>
          <svg aria-hidden viewBox="0 0 100 50" preserveAspectRatio="none" className="absolute inset-0 size-full">
            {NODES.map((n) => (
              <line
                key={n.id}
                x1={50}
                y1={25}
                x2={n.x}
                y2={n.y / 2}
                vectorEffect="non-scaling-stroke"
                className={cn(
                  "stroke-primary/40 transition-opacity duration-(--dur-fast)",
                  active && active !== n.id ? "opacity-25" : "opacity-100",
                )}
                strokeWidth={1}
                strokeDasharray="3 4"
              />
            ))}
          </svg>
          <div
            translate="no"
            className="surface-raised absolute top-1/2 left-1/2 flex size-28 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full font-heading text-xl font-semibold tracking-tight"
          >
            LabLint
          </div>
          {NODES.map((n) => (
            <button
              key={n.id}
              type="button"
              onMouseEnter={() => setActive(n.id)}
              onFocus={() => setActive(n.id)}
              onBlur={() => setActive(null)}
              aria-describedby="deps-detail"
              style={{ left: `${n.x}%`, top: `${n.y}%` }}
              className={cn(
                "surface absolute w-56 -translate-x-1/2 -translate-y-1/2 rounded-2xl px-4 py-3 text-left transition-opacity duration-(--dur-fast)",
                active && active !== n.id ? "opacity-25" : "opacity-100",
              )}
            >
              <span className="block text-[0.9375rem] font-medium">{n.title}</span>
              <span className="block text-xs text-muted-foreground">{n.tech}</span>
            </button>
          ))}
        </div>
        <p
          id="deps-detail"
          aria-live="polite"
          className="mt-6 hidden min-h-14 max-w-2xl text-[0.9375rem] leading-relaxed text-muted-foreground md:block"
        >
          {current ? current.text : "Hover or focus a part to see what it does."}
        </p>

        {/* Small screens: the same content as a list. */}
        <ul className="mt-10 grid gap-3 md:hidden">
          {NODES.map((n) => (
            <li key={n.id} className="surface rounded-2xl p-5">
              <p className="font-medium">{n.title}</p>
              <p className="text-xs text-muted-foreground">{n.tech}</p>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{n.text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
