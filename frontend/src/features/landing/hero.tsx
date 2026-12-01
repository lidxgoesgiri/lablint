import Link from "next/link";
import { RoughHighlight } from "@/components/motion/rough-highlight";
import { buttonVariants } from "@/components/ui/button";
import { EXAMPLE_RUN_ID } from "@/lib/api/runs-mock";
import { HeroBackdrop } from "./hero-backdrop";
import { HeroSandbox } from "./hero-sandbox";
import { HeroSection } from "./hero-section";

const LINES = ["Every number in", "your lab report,"];
const KEYWORD = "recomputed.";

/**
 * Section 1 (docs/ui-ux.md 4.1). The headline is server-rendered text with a CSS line reveal, so
 * the largest paint never waits for JavaScript; the highlight and the background arrive after it.
 */
export function Hero() {
  return (
    <HeroSection>
      <div className="mx-auto grid w-full max-w-7xl items-center gap-x-12 gap-y-14 px-4 sm:px-6 lg:grid-cols-[1.05fr_1fr]">
        <div data-hero="copy" data-reveal className="min-w-0">
          <p className="mb-6 inline-flex items-center rounded-full border border-border bg-surface px-3 py-1 text-[0.8125rem] text-muted-foreground">
            For physics lab reports: pendulum and Ohm’s law
          </p>
          <h1 id="hero-title" className="type-display">
            {LINES.map((line, i) => (
              <span key={line} className="-mx-3 block overflow-hidden px-3 pb-[0.08em]">
                <span className="hero-line block" style={{ animationDelay: `${i * 70}ms` }}>
                  {line}
                </span>
              </span>
            ))}
            <span className="-mx-3 block overflow-hidden px-3 pb-[0.12em]">
              <span className="hero-line block" style={{ animationDelay: "140ms" }}>
                {/* Marked like a number the engine has read. The stroke draws once the reveal (740 ms) is done. */}
                <RoughHighlight delay={800} className="-mx-2 px-2">
                  {KEYWORD}
                </RoughHighlight>
              </span>
            </span>
          </h1>
          <p className="type-lead mt-7 max-w-[34rem] text-muted-foreground">
            An AI model only reads the structure of your report. A deterministic engine recomputes every mean,
            uncertainty, fit and conclusion, and shows the calculation behind each flag.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <Link href="/check" className={buttonVariants({ size: "lg" })}>
              Check a report
            </Link>
            <Link href={`/runs/${EXAMPLE_RUN_ID}`} className={buttonVariants({ size: "lg", variant: "outline" })}>
              See an example
            </Link>
          </div>
        </div>
        <div data-hero="sandbox" className="min-w-0">
          <HeroSandbox />
        </div>
      </div>
      {/* Last in the section, so its pause control comes after the hero's own actions in the tab order. */}
      <HeroBackdrop />
    </HeroSection>
  );
}
