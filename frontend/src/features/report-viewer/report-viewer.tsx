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

const MARK_STYLE: Record<Severity | "item", string> = {
  error: "bg-sev-error/12 border-l-sev-error border-solid",
  warning: "bg-sev-warning/10 border-l-sev-warning border-dashed",
  info: "bg-sev-info/10 border-l-sev-info border-dotted",
  item: "bg-primary/8 border-l-primary/70 border-solid",
};

/**
 * The report rendered from the document model as plain text (PRD 15: no HTML from the report).
 * Marked anchors are buttons, so highlights work with a keyboard as well as a pointer.
 */
export function ReportViewer({ document, marks, selectedId, onSelect, className }: Props) {
  const pages = groupByPage(document.elements);
  return (
    <article aria-label={`Report: ${document.source.filename}`} className={cn("space-y-1 text-sm leading-relaxed", className)}>
      {pages.map(([page, elements]) => (
        <section key={page ?? "all"} aria-label={page ? `Page ${page}` : undefined} className="space-y-1">
          {page !== null && (
            <p className="pt-3 pb-1 text-xs text-muted-foreground tabular" aria-hidden>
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
          <span className="text-xs text-muted-foreground">Table</span>
        </Marked>
        <div className="overflow-x-auto">
          <table className="mt-1 w-auto border-collapse text-xs tabular">
            <tbody>
              {el.rows.map((row, r) => (
                <tr key={r} className={r === 0 ? "text-muted-foreground" : undefined}>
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
    <Tag scope={header ? "col" : undefined} className="border border-border px-2 py-1 text-left font-normal">
      <Marked id={cell.id} {...rest}>
        {cell.text || (cell.formula ? <span className="text-sev-warning">={cell.formula}</span> : "")}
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
  children,
}: Omit<ElementProps, "el"> & { id: string; block?: boolean; children: ReactNode }) {
  const mark = marks[id];
  if (!mark) {
    if (block) return null;
    return (
      <p id={anchorDomId(id)} tabIndex={-1} className="px-2 py-0.5 outline-none">
        {children}
      </p>
    );
  }
  const Icon = mark.severity ? SEVERITY_ICON[mark.severity] : null;
  const selected = selectedId === id;
  return (
    <button
      type="button"
      id={anchorDomId(id)}
      aria-pressed={selected}
      aria-label={`${mark.label}: ${typeof children === "string" ? children : "table"}`}
      onClick={() => onSelect?.(id)}
      className={cn(
        "relative flex w-full items-start gap-1.5 rounded-sm border-l-2 px-2 py-0.5 text-left transition-colors duration-(--dur-instant) hover:brightness-125",
        MARK_STYLE[mark.severity ?? "item"],
      )}
    >
      {Icon && mark.severity && (
        <Icon aria-hidden className={cn("mt-1 size-3.5 shrink-0", SEVERITY_TEXT[mark.severity])} />
      )}
      <span>{children}</span>
      {selected && (
        <motion.span
          layoutId="report-selection"
          transition={spring.tactile}
          aria-hidden
          className="pointer-events-none absolute inset-0 rounded-sm ring-2 ring-ring"
        />
      )}
    </button>
  );
}
