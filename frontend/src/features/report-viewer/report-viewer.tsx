"use client";

import { motion } from "motion/react";
import type { ReactNode } from "react";
import type { Cell, DocElement, DocumentModel, Severity } from "@/lib/api/types";
import { SEVERITY_ICON, SEVERITY_TEXT } from "@/features/flags/severity";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";

/** A highlighted anchor. `severity` marks a flag; without it the mark is an extracted item. */
export type Mark = { label: string; severity?: Severity };

type Props = {
  document: DocumentModel;
  marks: Record<string, Mark>;
  selectedId?: string | null;
  onSelect?: (anchorId: string) => void;
  className?: string;
};

export const anchorDomId = (id: string) => `anchor-${id}`;

/** Scrolls the report to an anchor and moves focus there ("Show in report"). */
export function showAnchor(id: string) {
  const el = document.getElementById(anchorDomId(id));
  if (!el) return;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ block: "center", behavior: reduced ? "auto" : "smooth" });
  el.focus({ preventScroll: true });
}

// Fill and edge bar per kind of mark. Flags also carry their severity icon, so color is never the only cue.
const MARK_FILL: Record<Severity | "item", string> = {
  error: "bg-sev-error/10",
  warning: "bg-sev-warning/10",
  info: "bg-sev-info/10",
  item: "bg-primary/7",
};
const MARK_BAR: Record<Severity | "item", string> = {
  error: "bg-sev-error",
  warning: "bg-sev-warning",
  info: "bg-sev-info",
  item: "bg-primary/60",
};

/**
 * The report rendered from the document model as plain text (PRD 15: no HTML from the report).
 * Marked anchors are buttons, so highlights work with a keyboard as well as a pointer.
 */
export function ReportViewer({ document, marks, selectedId, onSelect, className }: Props) {
  const pages = groupByPage(document.elements);
  return (
    <article
      aria-label={`Report: ${document.source.filename}`}
      // The student's own words and numbers: browser translation would break the match with the anchors.
      translate="no"
      className={cn("space-y-0.5 text-[0.9375rem] leading-relaxed", className)}
    >
      {pages.map(([page, elements]) => (
        <section
          key={page ?? "all"}
          aria-label={page ? `Page ${page}` : undefined}
          // Long PDFs: pages far from the viewport skip layout and paint until they are needed.
          className={cn("space-y-0.5", page !== null && "[contain-intrinsic-size:auto_50rem] [content-visibility:auto]")}
        >
          {page !== null && (
            <p className="tabular px-3 pt-4 pb-1 text-xs text-faint" aria-hidden>
              Page {page}
            </p>
          )}
          {elements.map((el) => (
            <ElementView key={el.id} el={el} marks={marks} selectedId={selectedId} onSelect={onSelect} />
          ))}
        </section>
      ))}
    </article>
  );
}

/** The report in its card: the file name on the shell, the text in a well. */
export function ReportPanel({ hint, className, ...viewer }: Props & { hint?: string }) {
  return (
    <section aria-labelledby="report-heading" className={cn("surface min-w-0 self-start rounded-3xl p-2", className)}>
      <div className="px-4 pt-3 pb-4">
        <h2 id="report-heading" className="text-lg">
          Report
        </h2>
        <p className="tabular mt-0.5 text-xs text-muted-foreground">{viewer.document.source.filename}</p>
        {hint && <p className="mt-2 text-[0.8125rem] leading-relaxed text-muted-foreground">{hint}</p>}
      </div>
      <div className="well rounded-2xl px-1 py-3 sm:px-3 sm:py-4">
        <ReportViewer {...viewer} />
      </div>
    </section>
  );
}

function groupByPage(elements: DocElement[]): [number | null, DocElement[]][] {
  const groups = new Map<number | null, DocElement[]>();
  for (const el of elements) {
    const key = el.page ?? null;
    groups.set(key, [...(groups.get(key) ?? []), el]);
  }
  return [...groups.entries()];
}

type ElementProps = Omit<Props, "document" | "className"> & { el: DocElement };

function ElementView({ el, marks, selectedId, onSelect }: ElementProps) {
  if (el.type === "table") {
    return (
      <div className="py-2">
        <Marked id={el.id} marks={marks} selectedId={selectedId} onSelect={onSelect} block>
          <span className="text-[0.8125rem] text-muted-foreground">Table</span>
        </Marked>
        <div className="mx-3 mt-1.5 w-fit max-w-[calc(100%-1.5rem)] overflow-x-auto rounded-xl border border-border">
          <table className="tabular border-collapse text-[0.8125rem]">
            <tbody>
              {el.rows.map((row, r) => (
                <tr key={r} className={cn("border-border not-last:border-b", r === 0 && "bg-surface-raised text-muted-foreground")}>
                  {row.map((cell) => (
                    <TableCell key={cell.id} cell={cell} header={r === 0} marks={marks} selectedId={selectedId} onSelect={onSelect} />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  const text = el.type === "equation" ? <span className="tabular">{el.text}</span> : el.text;
  return (
    <Marked id={el.id} marks={marks} selectedId={selectedId} onSelect={onSelect}>
      {text}
    </Marked>
  );
}

function TableCell({ cell, header, ...rest }: Omit<ElementProps, "el"> & { cell: Cell; header: boolean }) {
  const Tag = header ? "th" : "td";
  return (
    <Tag scope={header ? "col" : undefined} className="border-border px-1 py-0.5 text-left font-normal not-last:border-r">
      <Marked id={cell.id} {...rest} cell>
        {cell.text ||
          (cell.formula ? (
            <span className="text-sev-warning">
              {cell.formula.startsWith("=") ? cell.formula : `=${cell.formula}`}
            </span>
          ) : (
            ""
          ))}
      </Marked>
    </Tag>
  );
}

function Marked({
  id,
  marks,
  selectedId,
  onSelect,
  block,
  cell,
  children,
}: Omit<ElementProps, "el"> & { id: string; block?: boolean; cell?: boolean; children: ReactNode }) {
  const mark = marks[id];
  const pad = cell ? "px-2 py-1" : "px-3 py-1";
  if (!mark) {
    if (block) return null;
    return (
      <p id={anchorDomId(id)} className={pad}>
        {children}
      </p>
    );
  }
  const kind = mark.severity ?? "item";
  const Icon = mark.severity ? SEVERITY_ICON[mark.severity] : null;
  const selected = selectedId === id;
  return (
    <button
      type="button"
      id={anchorDomId(id)}
      aria-pressed={selected}
      aria-label={`${mark.label}: ${typeof children === "string" ? children : "table"}`}
      onClick={() => onSelect?.(id)}
      className={cn("hover-wash relative flex w-full items-start gap-2 rounded-lg text-left", pad, MARK_FILL[kind])}
    >
      <span aria-hidden className={cn("absolute inset-y-1.5 left-0 w-0.5 rounded-full", MARK_BAR[kind])} />
      {Icon && mark.severity && <Icon aria-hidden className={cn("mt-1 size-4 shrink-0", SEVERITY_TEXT[mark.severity])} />}
      <span>{children}</span>
      {selected && (
        // One ring that springs from anchor to anchor (two-way highlighting, FR-CF-1).
        <motion.span
          layoutId="report-selection"
          transition={spring.tactile}
          aria-hidden
          style={{ borderRadius: 12 }}
          className="pointer-events-none absolute inset-0 ring-2 ring-ring"
        />
      )}
    </button>
  );
}
