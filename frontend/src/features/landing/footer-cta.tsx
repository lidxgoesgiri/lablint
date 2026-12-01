"use client";

import Link from "next/link";
import { motion, useMotionValue, useSpring } from "motion/react";
import { useRef } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

const REPO = "https://github.com/lidxgoesgiri/lablint";

/** Section 8 (docs/ui-ux.md 4.8): magnetic CTA plus repo link, limits and privacy note. */
export function FooterCta() {
  return (
    <footer className="relative overflow-hidden border-t border-border">
      <div
        aria-hidden
        className="absolute inset-x-0 top-0 -z-10 h-96 bg-[radial-gradient(ellipse_at_top,color-mix(in_oklch,var(--primary)_12%,transparent),transparent_70%)]"
      />
      <div className="mx-auto max-w-7xl px-4 py-24 text-center">
        <h2 className="mx-auto max-w-3xl text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
          Find the wrong number before your grader does.
        </h2>
        <p className="mx-auto mt-4 max-w-xl text-muted-foreground">
          Free, no account. Upload a report, confirm what was read, and get every flag with its calculation trace.
        </p>
        <div className="mt-10 flex justify-center">
          <MagneticCta />
        </div>
      </div>

      <div className="mx-auto grid max-w-7xl gap-8 border-t border-border px-4 py-12 text-sm md:grid-cols-3">
        <div>
          <p className="font-semibold">LabLint</p>
          <p className="mt-2 text-muted-foreground">Every number in your lab report, recomputed.</p>
          <a href={REPO} className="mt-3 inline-block text-primary underline-offset-4 hover:underline">
            Source on GitHub
          </a>
        </div>
        <div id="limits">
          <h3 className="font-medium">Limits</h3>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-muted-foreground">
            <li>DOCX, PDFs with a text layer, XLSX and CSV. No OCR, no handwriting.</li>
            <li>Lab profiles for the simple pendulum and Ohm&apos;s law.</li>
            <li>The example reports on this page are synthetic.</li>
            <li>LabLint explains mistakes. It never rewrites your report.</li>
          </ul>
        </div>
        <div>
          <h3 className="font-medium">Privacy and AI</h3>
          <p className="mt-2 text-muted-foreground">
            Report structure is read by free AI models through OpenRouter, which may keep what they receive. Do not
            upload personal data. Uploaded files are deleted within 24 hours. The AI never decides whether a number is
            right; the engine does.
          </p>
        </div>
      </div>
    </footer>
  );
}

function MagneticCta() {
  const ref = useRef<HTMLDivElement>(null);
  const tier = useDeviceTier();
  const reduced = useReducedMotion();
  const active = !tier.coarse && !reduced;
  const x = useSpring(useMotionValue(0), spring.magnetic);
  const y = useSpring(useMotionValue(0), spring.magnetic);

  return (
    <motion.div
      ref={ref}
      style={{ x, y }}
      onPointerMove={(e) => {
        if (!active || !ref.current) return;
        const r = ref.current.getBoundingClientRect();
        x.set((e.clientX - (r.left + r.width / 2)) * 0.25);
        y.set((e.clientY - (r.top + r.height / 2)) * 0.35);
      }}
      onPointerLeave={() => {
        x.set(0);
        y.set(0);
      }}
      className="p-4"
    >
      <Link
        href="/check"
        className={cn(
          buttonVariants({ size: "lg" }),
          "group relative h-12 overflow-hidden rounded-full px-7 text-base",
        )}
      >
        <span
          aria-hidden
          className="pointer-events-none absolute inset-y-0 left-0 w-1/3 -translate-x-[120%] bg-white/40 blur-md group-hover:[animation:sheen_900ms_var(--ease-editorial)]"
        />
        <span className="relative">Check a report</span>
      </Link>
    </motion.div>
  );
}
