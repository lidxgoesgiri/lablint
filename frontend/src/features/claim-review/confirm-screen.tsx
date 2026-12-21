"use client";

import { AnimatePresence, motion } from "motion/react";
import { CircleAlert, Pencil, Plus, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import type { ClaimGraph, DocumentModel, RejectedItem } from "@/lib/api/types";
import { ReportPanel, showAnchor, type Mark } from "@/features/report-viewer/report-viewer";
import { duration, spring, stagger } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { ItemEditor } from "./item-editor";
import { LeftOut } from "./left-out";
import {
  KINDS,
  KIND_LABEL,
  anchorText,
  blankItem,
  itemsOf,
  summary,
  withItem,
  withRestored,
  withoutItem,
  type Item,
  type ItemKind,
} from "./items";

type Props = {
  document: DocumentModel;
  graph: ClaimGraph;
  /** Items the API's validators kept out of the graph. */
  rejected?: RejectedItem[];
  onConfirm: (graph: ClaimGraph) => void;
  confirming?: boolean;
  /** Error from saving or confirming the edited claims. */
  error?: string | null;
};

const SINGULAR: Record<ItemKind, string> = {
  quantities: "Quantity",
  formulas: "Formula",
  claims: "Claim",
  statements: "Statement",
};

// Items have no id in the claim graph, so each row gets one that survives edits and deletions.
// Without it, deleting a row would animate out the last row of the list instead. The selection and
// the open editor go by it too: a position in the list means another item once a row above it
// comes or goes.
const rowIds = new WeakMap<object, string>();
let nextRowId = 0;
function rowId(data: object): string {
  let id = rowIds.get(data);
  if (!id) {
    id = `row-${nextRowId++}`;
    rowIds.set(data, id);
  }
  return id;
}

/**
 * Two-panel confirmation (PRD 8.1 step 4, FR-CF-1, FR-CF-2). Left: the report with every
 * extracted item highlighted. Right: the items. Selecting either side selects the other.
 */
export function ConfirmScreen({ document, graph: initial, rejected = [], onConfirm, confirming, error }: Props) {
  const [graph, setGraph] = useState(initial);
  const [selected, setSelected] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  // The row "Add item" made, until it is saved. It lives only as long as its editor is open.
  const [newKey, setNewKey] = useState<string | null>(null);
  const [addKind, setAddKind] = useState<ItemKind>("claims");
  // The last deleted item, kept so one click brings it back.
  const [removed, setRemoved] = useState<Item | null>(null);

  // Edits live in this screen until they are confirmed, so warn before a reload or tab close drops them.
  const dirty = graph !== initial;
  useEffect(() => {
    if (!dirty || confirming) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, confirming]);

  const items = useMemo(() => KINDS.flatMap((k) => itemsOf(graph, k)), [graph]);
  const columns = graph.quantities.filter((q) => q.kind === "data_column").map((q) => q.name);
  const byKey = new Map(items.map((it) => [rowId(it.data), it]));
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
    const current = matches.findIndex((it) => rowId(it.data) === selected);
    const next = matches[(current + 1) % matches.length];
    const key = rowId(next.data);
    setSelected(key);
    window.document.getElementById(`item-${key}`)?.scrollIntoView({ block: "nearest" });
    window.document.getElementById(`item-${key}`)?.focus({ preventScroll: true });
  };

  const selectItem = (key: string) => {
    setSelected(key);
    const it = byKey.get(key);
    if (it) showAnchor(it.data.anchor_id);
  };

  /** Opens the editor of one row, or closes the open one. A row that was added and never saved goes with its editor. */
  const edit = (key: string | null) => {
    const unsaved = newKey ? byKey.get(newKey) : undefined;
    if (unsaved) setGraph((g) => withoutItem(g, unsaved));
    setNewKey(null);
    setEditing(key);
  };

  const remove = (it: Item) => {
    setGraph((g) => withoutItem(g, it));
    // A blank item that was never saved just goes away; there is nothing to undo.
    if (rowId(it.data) !== newKey) setRemoved(it);
    setSelected(null);
    edit(null);
  };

  const undo = () => {
    if (!removed) return;
    setGraph((g) => withRestored(g, removed));
    setRemoved(null);
  };

  const add = () => {
    const anchorId = selectedItem?.data.anchor_id ?? document.elements[0]?.id ?? "";
    const data = blankItem(addKind, anchorId, anchorText(document, anchorId));
    setGraph((g) => ({ ...g, [addKind]: [...g[addKind], data] }));
    const key = rowId(data);
    setSelected(key);
    setEditing(key);
    setNewKey(key);
  };

  const save = (prev: Item, next: Item) => {
    rowIds.set(next.data, rowId(prev.data));
    setGraph((g) => withItem(g, next));
    setEditing(null);
    setNewKey(null);
  };

  // Why the check cannot start yet, if it cannot. An empty list would "check out" with nothing checked.
  const blocked =
    editing !== null ? "Save or cancel the open edit first" : items.length === 0 ? "Add at least one item to check" : null;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,27rem)]">
      <ReportPanel
        document={document}
        marks={marks}
        selectedId={selectedItem?.data.anchor_id ?? null}
        onSelect={selectFromReport}
        hint="Highlighted text is where each item was read. Select a highlight to find its item."
      />

      <section aria-labelledby="items-heading" className="min-w-0 space-y-6">
        <div className="px-1 pt-3">
          <h2 id="items-heading" className="text-lg">
            What LabLint read
          </h2>
          <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
            The AI model only reads the report. Fix anything it misread, then the engine recomputes every number.
          </p>
          {items.length === 0 && (
            <p className="mt-4 rounded-2xl border border-dashed border-border-strong p-4 text-sm">
              Nothing was read from this report. Add the quantities, formulas and claims by hand.
            </p>
          )}
          {rejected.length > 0 && (
            <div className="mt-4">
              {/* Grouped by the graph as the API sent it, so the lists stay put while items are edited. */}
              <LeftOut items={rejected} graph={initial} />
            </div>
          )}
        </div>

        {KINDS.map((kind) => {
          const list = items.filter((it) => it.kind === kind);
          if (list.length === 0) return null;
          return (
            <div key={kind}>
              <h3 className="mb-2 px-1 font-sans text-[0.8125rem] font-medium tracking-normal text-muted-foreground">
                {KIND_LABEL[kind]} <span className="tabular text-faint">{list.length}</span>
              </h3>
              <ul className="relative space-y-1.5">
                <AnimatePresence initial={true} mode="popLayout">
                  {list.map((it, i) => {
                    const key = rowId(it.data);
                    const isSel = key === selected;
                    return (
                      // Rows move and resize with FLIP transforms; nothing here animates height.
                      <motion.li
                        key={key}
                        layout
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0, transition: { ...spring.snappy, delay: i * stagger.tight } }}
                        exit={{ opacity: 0, x: -16, transition: { duration: duration.fast } }}
                        transition={spring.fluid}
                        style={{ borderRadius: 20 }}
                        className={cn(
                          "relative overflow-hidden border p-1",
                          isSel
                            ? "border-primary/50 bg-surface-raised shadow-(--shadow-raised)"
                            : "border-border bg-surface shadow-(--shadow-surface)",
                        )}
                      >
                        <motion.div layout="position" transition={spring.fluid} className="flex items-center gap-0.5">
                          <button
                            type="button"
                            id={`item-${key}`}
                            aria-pressed={isSel}
                            onClick={() => selectItem(key)}
                            className="hover-wash min-w-0 flex-1 rounded-xl px-3 py-2 text-left"
                          >
                            <span translate="no" className="tabular block text-sm break-words">
                              {summary(it) || "New item"}
                            </span>
                            <span translate="no" className="mt-0.5 block truncate text-xs text-muted-foreground">
                              “{it.data.source_text}”
                            </span>
                          </button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Edit ${summary(it)}`}
                            aria-expanded={editing === key}
                            onClick={() => {
                              setSelected(key);
                              edit(editing === key ? null : key);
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
                        </motion.div>
                        {editing === key && (
                          <motion.div
                            layout="position"
                            initial={{ opacity: 0, y: -6 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={spring.fluid}
                          >
                            <ItemEditor
                              item={it}
                              document={document}
                              columns={columns}
                              onCancel={() => edit(null)}
                              onSave={(next) => save(it, next)}
                            />
                          </motion.div>
                        )}
                      </motion.li>
                    );
                  })}
                </AnimatePresence>
              </ul>
            </div>
          );
        })}

        <div aria-live="polite">
          {removed && (
            <p className="surface flex items-center justify-between gap-3 rounded-2xl py-2 pr-2 pl-4 text-sm">
              <span className="min-w-0 truncate">
                Removed <span translate="no" className="tabular">{summary(removed)}</span>
              </span>
              <Button type="button" variant="outline" size="sm" onClick={undo}>
                Undo
              </Button>
            </p>
          )}
        </div>

        <div className="well flex flex-wrap items-end gap-2 rounded-2xl p-3">
          <div className="min-w-0 flex-1">
            <label htmlFor="add-kind" className="mb-1.5 block text-[0.8125rem] text-muted-foreground">
              Missing something?
            </label>
            <select
              id="add-kind"
              value={addKind}
              onChange={(e) => setAddKind(e.target.value as ItemKind)}
              className="h-9 w-full rounded-lg border border-input bg-surface px-2.5 text-sm text-foreground"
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
      </section>

      {/* Sticky across both panels, so the next step is in reach wherever you are in the report or the
          list (on a phone the list sits below the whole report). Not while an edit is open: it would cover the form. */}
      <div
        className={cn(
          "surface-raised z-10 rounded-3xl p-2 lg:col-start-2",
          editing === null && "sticky bottom-4",
        )}
      >
        {error && (
          <p
            role="alert"
            className="mb-2 flex items-start gap-2 rounded-2xl bg-sev-error/10 px-3 py-2 text-xs leading-relaxed text-sev-error"
          >
            <CircleAlert aria-hidden className="mt-0.5 size-3.5 shrink-0" />
            <span>{error}</span>
          </p>
        )}
        <Button
          type="button"
          size="lg"
          className="w-full"
          disabled={confirming || blocked !== null}
          onClick={() => onConfirm(graph)}
        >
          {confirming ? "Starting the check…" : "Looks right, check the numbers"}
        </Button>
        {blocked && <p className="px-3 pt-2 pb-1 text-center text-xs text-muted-foreground">{blocked}</p>}
      </div>
    </div>
  );
}
