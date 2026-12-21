"use client";

import Link from "next/link";
import { motion, useMotionValueEvent, useScroll } from "motion/react";
import { useState } from "react";
import { LogoMark } from "@/components/layout/logo-mark";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { buttonVariants } from "@/components/ui/button";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "#workflow", label: "How it works" },
  { href: "#features", label: "Features" },
  { href: "#limits", label: "Limits" },
];

/**
 * Global navbar (docs/ui-ux.md 4.0): full width at the top, a floating pill after 80px.
 * The pill is a separate layer that resizes with a FLIP transform and fades in, and the
 * items slide with `layout="position"`, so the morph only uses transform and opacity.
 */
export function Navbar() {
  const { scrollY, scrollYProgress } = useScroll();
  const [floating, setFloating] = useState(false);
  const tier = useDeviceTier();
  useMotionValueEvent(scrollY, "change", (y) => setFloating(y > 80));

  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-50 flex justify-center px-3">
      <motion.span
        aria-hidden
        initial={false}
        animate={{ opacity: floating ? 0 : 1 }}
        className="absolute inset-x-0 bottom-0 h-px bg-border"
      />
      <nav
        aria-label="Main"
        className={cn(
          "pointer-events-auto relative flex w-full items-center justify-between gap-6",
          floating ? "mt-3 max-w-2xl py-2 pr-2 pl-5" : "max-w-7xl px-1 py-4 sm:px-3",
        )}
      >
        <motion.span
          aria-hidden
          layout
          initial={false}
          animate={{ opacity: floating ? 1 : 0 }}
          transition={spring.fluid}
          style={{ borderRadius: 999 }}
          className={cn(
            "absolute inset-0 -z-10 border border-border shadow-(--shadow-navbar)",
            tier.low ? "bg-surface" : "bg-surface/85 backdrop-blur-[16px]",
          )}
        />
        <motion.div layout="position" transition={spring.fluid}>
          <Link href="/" translate="no" className="inline-flex h-9 items-center gap-2 font-heading text-lg font-semibold tracking-tight">
            <LogoMark className="size-6 shrink-0" />
            LabLint
          </Link>
        </motion.div>
        <motion.ul
          layout="position"
          transition={spring.fluid}
          className="hidden items-center gap-1 text-sm text-muted-foreground md:flex"
        >
          {LINKS.map((l) => (
            <li key={l.href}>
              <a href={l.href} className="hover-wash inline-block rounded-full px-3 py-1.5 hover:text-foreground">
                {l.label}
              </a>
            </li>
          ))}
        </motion.ul>
        <motion.div layout="position" transition={spring.fluid} className="flex items-center gap-1">
          <ThemeToggle />
          <Link href="/check" className={buttonVariants({ size: "sm" })}>
            Check a report
          </Link>
        </motion.div>
        {/* Reading progress (S). Inset so it stays inside the pill's rounded ends. */}
        <span aria-hidden className="absolute inset-x-6 bottom-0 h-px overflow-hidden">
          <motion.span style={{ scaleX: scrollYProgress }} className="block h-full origin-left bg-primary/70" />
        </span>
      </nav>
    </header>
  );
}
