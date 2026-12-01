"use client";

import Link from "next/link";
import { motion, useMotionValueEvent, useScroll } from "motion/react";
import { useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "#workflow", label: "How it works" },
  { href: "#features", label: "Features" },
  { href: "#limits", label: "Limits" },
];

/** Global navbar (docs/ui-ux.md 4.0): full width at the top, a floating pill after 80px. */
export function Navbar() {
  const { scrollY, scrollYProgress } = useScroll();
  const [floating, setFloating] = useState(false);
  const tier = useDeviceTier();
  useMotionValueEvent(scrollY, "change", (y) => setFloating(y > 80));

  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-50 flex justify-center">
      <motion.nav
        layout
        transition={spring.fluid}
        aria-label="Main"
        className={cn(
          "pointer-events-auto relative flex items-center justify-between gap-6 overflow-hidden",
          floating
            ? "mt-3 w-[min(44rem,calc(100%-1.5rem))] rounded-full border border-border bg-background/70 px-4 py-2 shadow-lg shadow-black/30"
            : "w-full max-w-none rounded-none border-b border-border bg-transparent px-6 py-4",
          floating && (tier.low ? "bg-background/95" : "backdrop-blur-[16px]"),
        )}
      >
        <motion.div layout="position">
          <Link href="/" className="font-semibold tracking-tight">
            LabLint
          </Link>
        </motion.div>
        <motion.ul layout="position" className="hidden items-center gap-5 text-sm text-muted-foreground sm:flex">
          {LINKS.map((l) => (
            <li key={l.href}>
              <a href={l.href} className="hover:text-foreground">
                {l.label}
              </a>
            </li>
          ))}
        </motion.ul>
        <motion.div layout="position">
          <Link href="/check" className={buttonVariants({ size: "sm" })}>
            Check a report
          </Link>
        </motion.div>
        {/* Reading progress hairline (S). */}
        <motion.span
          aria-hidden
          style={{ scaleX: scrollYProgress }}
          className="absolute inset-x-0 bottom-0 h-0.5 origin-left bg-primary/70"
        />
      </motion.nav>
    </header>
  );
}
