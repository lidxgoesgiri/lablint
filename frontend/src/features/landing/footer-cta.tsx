"use client";

import Link from "next/link";
import { motion, useMotionValue, useSpring } from "motion/react";
import { useRef } from "react";
import { LogoMark } from "@/components/layout/logo-mark";
import { AI_PROVIDERS } from "@/config/providers";
import { ReadAlong } from "@/components/motion/read-along";
import { buttonVariants } from "@/components/ui/button";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { useScrub } from "@/hooks/use-scrub";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

const REPO = "https://github.com/lidxgoesgiri/lablint";

/**
 * Section 8 (docs/ui-ux.md 4.8): magnetic CTA plus repo link, limits and privacy note. The panel
 * with the notes opens to its full width as it scrolls in.
 */
export function FooterCta() {
  const panel = useScrub<HTMLDivElement>(({ gsap, root, small, scrub }) => {
    gsap.fromTo(
      root,
      { clipPath: `inset(0% ${small ? 3 : 6}% round 32px)` },
      {
        clipPath: "inset(0% 0% round 24px)",
        ease: "none",
        // The panel is the last thing on the page: it is open by the time its bottom edge is in
        // view, which the end of the page always reaches.
        scrollTrigger: { trigger: root, start: "clamp(top bottom)", end: "clamp(bottom bottom)", scrub },
      },
    );
  });

  return (
    <footer className="field-cover relative isolate overflow-hidden border-t border-border">
      <div
        aria-hidden
        className="absolute inset-x-0 top-0 -z-10 h-96 bg-[radial-gradient(ellipse_at_top,var(--footer-glow),transparent_70%)]"
      />
      <div className="mx-auto max-w-7xl px-4 py-28 text-center sm:px-6 md:py-40">
        <ReadAlong className="mx-auto max-w-3xl" text="Find the wrong number before your grader does" highlight="wrong number" />
        <p className="type-lead mx-auto mt-5 max-w-xl text-muted-foreground">
          Free, no account. Upload a report, confirm what was read, and get every flag with its calculation trace.
        </p>
        <div className="mt-8 flex justify-center">
          <MagneticCta />
        </div>
      </div>

      <div className="mx-auto max-w-7xl px-4 pb-10 sm:px-6">
        <div
          ref={panel}
          data-reveal
          className="surface grid gap-x-10 gap-y-8 rounded-3xl p-7 text-sm leading-relaxed sm:p-9 md:grid-cols-3"
        >
          <div>
            <p translate="no" className="flex items-center gap-2 font-heading text-lg font-semibold tracking-tight">
              <LogoMark className="size-6 shrink-0" />
              LabLint
            </p>
            <p className="mt-2 text-muted-foreground">Every number in your lab report, recomputed.</p>
            <a
              href={REPO}
              className="mt-3 inline-block rounded-sm py-1 underline decoration-foreground/40 underline-offset-4 hover:decoration-foreground"
            >
              Source on GitHub
            </a>
          </div>
          <div id="limits" className="scroll-mt-28">
            <h3 className="text-base">Limits</h3>
            <ul className="mt-2 list-disc space-y-1.5 pl-4 text-muted-foreground marker:text-faint">
              <li>DOCX, PDFs with a text layer, XLSX and CSV. No OCR, no handwriting.</li>
              <li>Built-in profiles for the simple pendulum, Ohm’s law, density, and general physics labs.</li>
              <li>The example reports on this page are synthetic.</li>
              <li>LabLint explains mistakes. It never rewrites your report.</li>
            </ul>
          </div>
          <div>
            <h3 className="text-base">Privacy and AI</h3>
            <p className="mt-2 text-muted-foreground">
              Reports are read by an AI model at {AI_PROVIDERS}, which may keep what it receives. Do not upload
              personal data. Uploaded files are deleted within 24{"\u00a0"}hours. The AI may name the formula that belongs to
              a result; the engine does every calculation.
            </p>
          </div>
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
      <Link href="/check" className={cn(buttonVariants({ size: "lg" }), "group relative h-13 overflow-hidden px-8 text-base")}>
        <span
          aria-hidden
          className="pointer-events-none absolute inset-y-0 left-0 w-1/4 -translate-x-[120%] bg-(--btn-sheen) blur-md group-hover:[animation:sheen_900ms_var(--ease-editorial)]"
        />
        <span className="relative">Check a report</span>
      </Link>
    </motion.div>
  );
}
