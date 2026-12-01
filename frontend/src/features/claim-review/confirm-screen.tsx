"use client";

import { AnimatePresence, motion } from "motion/react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import type { ClaimGraph, DocumentModel } from "@/lib/api/types";
import { ReportViewer, showAnchor, type Mark } from "@/features/report-viewer/report-viewer";
import { duration, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { ItemEditor } from "./item-editor";
import {
  KINDS,
  KIND_LABEL,
  anchorText,
  blankItem,
  itemKey,
  itemsOf,
  summary,
  withItem,
  withoutItem,
  type Item,
  type ItemKind,
} from "./items";

type Props = {
  document: DocumentModel;
  graph: ClaimGraph;
  onConfirm: (graph: ClaimGraph) => void;
  confirming?: boolean;
};

const SINGULAR: Record<ItemKind, string> = {
  quantities: "Quantity",
  formulas: "Formula",
  claims: "Claim",
  statements: "Statement",
};

/**
 * Two-panel confirmation (PRD 8.1 step 4, FR-CF-1, FR-CF-2). Left: the report with every
 * extracted item highlighted. Right: the items. Selecting either side selects the other.
 */
export function ConfirmScreen({ document, graph: initial, onConfirm, confirming }: Props) {
  const [graph, setGraph] = useState(initial);
  const [selected, setSelected] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [newKey, setNewKey] = useState<string | null>(null);
  const [addKind, setAddKind] = useState<ItemKind>("claims");

  const items = useMemo(() => KINDS.flatMap((k) => itemsOf(graph, k)), [graph]);
  const byKey = new Map(items.map((it) => [itemKey(it.kind, it.index), it]));
  const selectedItem = selected ? byKey.get(selected) : undefined;

  const marks = useMemo(() => {
    const m: Record<string, Mark> = {};
    for (const it of items) {
      const label = `${SINGULAR[it.kind]} ${summary(it)}`;
      const prev = m[it.data.anchor_id];
      m[it.data.anchor_id] = { label: prev ? `${prev.label}; ${label}` : label };
    }
    return m;
  }, [items]);

  const selectFromReport = (anchorId: string) => {
    const matches = items.filter((it) => it.data.anchor_id === anchorId);
    if (matches.length === 0) return;
    // Clicking the same highlight again cycles through items that share the anchor.
    const current = matches.findIndex((it) => itemKey(it.kind, it.index) === selected);
    const next = matches[(current + 1) % matches.length];
    const key = itemKey(next.kind, next.index);
    setSelected(key);
    window.document.getElementById(`item-${key}`)?.scrollIntoView({ block: "nearest" });
    window.document.getElementById(`item-${key}`)?.focus({ preventScroll: true });
  };

  const selectItem = (key: string) => {
    setSelected(key);
    const it = byKey.get(key);
    if (it) showAnchor(it.data.anchor_id);
  };

  const remove = (it: Item) => {
    setGraph((g) => withoutItem(g, it.kind, it.index));
    setSelected(null);
    setEditing(null);
  };

  const add = () => {
    const anchorId = selectedItem?.data.anchor_id ?? document.elements[0]?.id ?? "";
    const data = blankItem(addKind, anchorId, anchorText(document, anchorId));
    const index = graph[addKind].length;
    setGraph((g) => ({ ...g, [addKind]: [...g[addKind], data] }));
    const key = itemKey(addKind, index);
    setSelected(key);
    setEditing(key);
    setNewKey(key);
  };

  const cancelEdit = (it: Item) => {
    if (newKey === itemKey(it.kind, it.index)) remove(it);
    setEditing(null);
    setNewKey(null);
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
      <section aria-labelledby="report-heading" className="min-w-0 rounded-xl border border-border bg-card p-4">
        <h2 id="report-heading" className="mb-2 text-sm font-medium">
          Report <span className="text-muted-foreground">· {document.source.filename}</span>
        </h2>
        <p className="mb-3 text-xs text-muted-foreground">Highlighted text is where each item was read. Select a highlight to find its item.</p>
        <ReportViewer
          document={document}
          marks={marks}
          selectedId={selectedItem?.data.anchor_id ?? null}
          onSelect={selectFromReport}
        />
      </section>

      <section aria-labelledby="items-heading" className="min-w-0 space-y-4">
        <div className="rounded-xl border border-border bg-card p-4">
          <h2 id="items-heading" className="text-sm font-medium">
            What LabLint read
          </h2>
          <p className="mt-1 text-xs text-muted-foreground">
            The AI model only reads the report. Fix anything it misread, then the engine recomputes every number.
          </p>
          {items.length === 0 && (
            <p className="mt-3 rounded-md border border-dashed border-border p-3 text-sm">
              Nothing was read from this report. Add the quantities, formulas and claims by hand.
            </p>
          )}
        </div>

        {KINDS.map((kind) => {
          const list = items.filter((it) => it.kind === kind);
          if (list.length === 0) return null;
          return (
            <div key={kind}>
              <h3 className="mb-2 text-xs text-muted-foreground">
                {KIND_LABEL[kind]} <span className="tabular">({list.length})</span>
              </h3>
              <ul className="space-y-2">
                <AnimatePresence initial={true}>
                  {list.map((it, i) => {
                    const key = itemKey(it.kind, it.index);
                    const isSel = key === selected;
                    return (
                      <motion.li
                        key={key}
                        layout
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0, transition: { ...spring.snappy, delay: i * stagger.tight } }}
                        exit={{ opacity: 0, height: 0, transition: { duration: duration.fast } }}
                        className={cn(
                          "rounded-lg border bg-card transition-colors duration-(--dur-instant)",
                          isSel ? "border-ring/60" : "border-border",
                        )}
                      >
                        <div className="flex items-start gap-1 p-1">
                          <button
                            type="button"
                            id={`item-${key}`}
                            aria-pressed={isSel}
                            onClick={() => selectItem(key)}
                            className="min-w-0 flex-1 rounded-md px-2 py-1.5 text-left hover:bg-accent"
                          >
                            <span className="block text-sm tabular">{summary(it) || "New item"}</span>
                            <span className="block truncate text-xs text-muted-foreground">“{it.data.source_text}”</span>
                          </button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Edit ${summary(it)}`}
                            aria-expanded={editing === key}
                            onClick={() => {
                              setSelected(key);
                              setEditing(editing === key ? null : key);
                            }}
                          >
                            <Pencil aria-hidden />
                          </Button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Delete ${summary(it)}`}
                            onClick={() => remove(it)}
                          >
                            <Trash2 aria-hidden />
                          </Button>
                        </div>
                        {editing === key && (
                          <ItemEditor
                            item={it}
                            document={document}
                            onCancel={() => cancelEdit(it)}
                            onSave={(next) => {
                              setGraph((g) => withItem(g, next));
                              setEditing(null);
                              setNewKey(null);
                            }}
                          />
                        )}
                      </motion.li>
                    );
                  })}
                </AnimatePresence>
              </ul>
            </div>
          );
        })}

        <div className="flex flex-wrap items-end gap-2 rounded-xl border border-dashed border-border p-3">
          <div>
            <label htmlFor="add-kind" className="mb-1 block text-xs text-muted-foreground">
              Missing something?
            </label>
            <select
              id="add-kind"
              value={addKind}
              onChange={(e) => setAddKind(e.target.value as ItemKind)}
              className="h-8 rounded-md border border-input bg-background px-2 text-sm"
            >
              {KINDS.map((k) => (
                <option key={k} value={k}>
                  {SINGULAR[k]}
                </option>
              ))}
            </select>
          </div>
          <Button type="button" variant="outline" onClick={add} disabled={editing !== null}>
            <Plus aria-hidden /> Add item
          </Button>
        </div>

        <div className="sticky bottom-4 rounded-xl border border-border bg-popover/95 p-3 backdrop-blur">
          <Button
            type="button"
            size="lg"
            className="w-full"
            disabled={confirming || editing !== null}
            onClick={() => onConfirm(graph)}
          >
            {confirming ? "Starting the check…" : "Looks right, check the numbers"}
          </Button>
          {editing !== null && (
            <p className="mt-2 text-center text-xs text-muted-foreground">Save or cancel the open edit first.</p>
          )}
        </div>
      </section>
    </div>
  );
}
