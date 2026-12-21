"use client";

import { Fragment } from "react";
import { useScrub } from "@/hooks/use-scrub";
import { useTheme, type ResolvedTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { RoughHighlight } from "./rough-highlight";

type Run = { words: string[]; marked: boolean };

// Where a word starts before the scroll reaches it: dim, yet above the 3:1 large text needs over the
// page and its particle field (WCAG 1.4.3), so a title can be read before it lights up. 40% of the
// title ink is 3.4:1 in the dark theme; the light theme needs 50% for 3.2:1.
const START: Record<ResolvedTheme, number> = { dark: 0.4, light: 0.5 };

/** The words of a title in reading order. The phrase to highlight, if any, stays one run. */
export function titleRuns(text: string, highlight?: string): Run[] {
  const at = highlight ? text.indexOf(highlight) : -1;
  const parts =
    highlight && at >= 0
      ? [
          { text: text.slice(0, at), marked: false },
          { text: highlight, marked: true },
          { text: text.slice(at + highlight.length), marked: false },
        ]
      : [{ text, marked: false }];
  return parts
    .map((part) => ({ words: part.text.split(/\s+/).filter(Boolean), marked: part.marked }))
    .filter((run) => run.words.length > 0);
}

type Props = {
  text: string;
  /** A phrase inside `text` that gets the marker stroke. */
  highlight?: string;
  id?: string;
  className?: string;
};

/**
 * A section title that reads along with the scroll: each word goes from dim to full in turn as
 * the title moves up the screen, and back again on the way down.
 *
 * The words are separate spans only for the eye. Assistive technology gets the whole title from
 * `aria-label` and skips the spans.
 */
export function ReadAlong({ text, highlight, id, className }: Props) {
  const { resolved } = useTheme();
  const ref = useScrub<HTMLHeadingElement>(({ gsap, root, scrub }) => {
    gsap.fromTo(
      "[data-word]",
      { opacity: START[resolved] },
      {
        opacity: 1,
        ease: "none",
        stagger: 0.3,
        // clamp(): the last title sits close to the end of the page and must still finish.
        scrollTrigger: { trigger: root, start: "clamp(top 88%)", end: "clamp(top 52%)", scrub },
      },
    );
  }, resolved);

  return (
    <h2 ref={ref} id={id} aria-label={text} className={cn("type-title", className)}>
      {titleRuns(text, highlight).map((run, i) => (
        <Fragment key={i}>
          {i > 0 && " "}
          {run.marked ? (
            // One unit, so the marker stroke comes up together with the words it marks.
            <span aria-hidden data-word>
              <RoughHighlight className="-mx-1.5 px-1.5">{run.words.join(" ")}</RoughHighlight>
            </span>
          ) : (
            run.words.map((word, j) => (
              <Fragment key={j}>
                {j > 0 && " "}
                <span aria-hidden data-word>
                  {word}
                </span>
              </Fragment>
            ))
          )}
        </Fragment>
      ))}
    </h2>
  );
}
