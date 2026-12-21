"use client";

import { useId, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import type { DocumentModel } from "@/lib/api/types";
import { anchorOptions, anchorText, decimalsOf, parseNumber, writtenValue, type Item, type ItemKind } from "./items";

type Values = Record<string, string>;
type Field = {
  key: string;
  label: string;
  type: "text" | "number" | "numbers" | "select";
  options?: string[];
  /** May be left empty: always, or as the form stands. */
  optional?: boolean | ((values: Values) => boolean);
  /** What the text has to match, and what to say when it does not. */
  must?: [RegExp, string];
  hint?: string;
  /** Names a data column: picked from the graph's, or typed when it has none. */
  column?: boolean;
  /** Asked only as the form stands. When it is not asked, the item keeps no value for it. */
  shown?: (values: Values) => boolean;
};

// The rules in this file are the API's for a claim graph (backend engine/graph.py). A save that
// breaks one comes back as "The request is not valid" for the whole graph, with no word on which item.
// Formulas refer to quantities by name, so a name is one word: "g ref" or "T²" cannot be one.
const NAME: Field["must"] = [/^[A-Za-z][A-Za-z0-9_]{0,63}$/, "Use letters, digits and _ only, starting with a letter, as in g_ref"];
// The signs of the engine's formula grammar (backend engine/expr/parser.py). It reads nothing else,
// not "²", "π", "×" or a decimal comma, and a formula it cannot read is skipped without a word.
const EXPR: Field["must"] = [/^[A-Za-z0-9_+\-*/^(). \t]+$/, "Use + - * / ^, brackets and a decimal point, as in 4*pi^2*L/T^2"];
// A fit is recomputed from the two data columns it names, y = slope · x + intercept (contracts 2).
const isFit = (v: Values) => ["slope", "intercept", "r2"].includes(v.stat);

const FIELDS: Record<ItemKind, Field[]> = {
  quantities: [
    { key: "name", label: "Name", type: "text", must: NAME },
    { key: "kind", label: "Kind", type: "select", options: ["constant", "data_column", "derived"] },
    { key: "unit", label: "Unit", type: "text", optional: true },
    { key: "value", label: "Value", type: "number", optional: (v) => v.kind !== "constant" },
    { key: "uncertainty", label: "Uncertainty", type: "number", optional: true },
    {
      key: "values",
      label: "Values",
      type: "numbers",
      optional: (v) => v.kind !== "data_column",
      hint: "Separate with ; or spaces",
    },
  ],
  formulas: [
    { key: "target", label: "Target", type: "text", must: NAME },
    { key: "expr", label: "Expression", type: "text", must: EXPR, hint: "+ - * / ^, brackets, sqrt, sin, cos, ln, pi…" },
  ],
  claims: [
    { key: "quantity", label: "Quantity", type: "text", must: NAME },
    {
      key: "stat",
      label: "Statistic",
      type: "select",
      options: ["value", "mean", "sd", "se", "n", "slope", "intercept", "r2", "percent_error"],
    },
    { key: "x", label: "x column", type: "text", must: NAME, optional: true, column: true, shown: isFit },
    {
      key: "y",
      label: "y column",
      type: "text",
      must: NAME,
      optional: true,
      column: true,
      shown: isFit,
      hint: "Both are needed to check the fit",
    },
    { key: "value", label: "Value", type: "number", hint: "As written in the report" },
    { key: "uncertainty", label: "Uncertainty", type: "number", optional: true },
    { key: "unit", label: "Unit", type: "text", optional: true },
  ],
  statements: [
    { key: "kind", label: "Kind", type: "select", options: ["agrees", "disagrees", "percent_error_only"] },
    { key: "quantity", label: "Quantity", type: "text", must: NAME },
    {
      key: "reference",
      label: "Reference",
      type: "text",
      must: NAME,
      // A statement that only gives a percent error compares with nothing.
      optional: (v) => v.kind === "percent_error_only",
      hint: "The quantity to compare with, as in g_ref",
    },
  ],
};

const isOptional = (f: Field, values: Values) => (typeof f.optional === "function" ? f.optional(values) : !!f.optional);

function toText(value: unknown): string {
  if (value == null) return "";
  if (Array.isArray(value)) return value.join("; ");
  return String(value);
}

type Props = {
  item: Item;
  document: DocumentModel;
  /** Names of the graph's data columns. */
  columns: string[];
  onSave: (item: Item) => void;
  onCancel: () => void;
};

/** Inline form to correct one extracted item (FR-CF-2). */
export function ItemEditor({ item, document, columns, onSave, onCancel }: Props) {
  const fields = FIELDS[item.kind];
  const data = item.data as Record<string, unknown>;
  const written = item.kind === "claims" ? writtenValue(item.data.value, item.data.decimals) : null;
  const [values, setValues] = useState<Values>(() =>
    Object.fromEntries([
      ...fields.map((f) => [f.key, f.key === "value" && written !== null ? written : toText(data[f.key])]),
      ["anchor_id", String(data.anchor_id ?? "")],
    ]),
  );
  const [errors, setErrors] = useState<Record<string, string>>({});
  const formId = useId();
  // A data file can add thousands of cells to this list: built once, not on every keystroke in the form.
  const anchorChoices = useMemo(
    () =>
      anchorOptions(document, String(data.anchor_id ?? "")).map((o) => (
        <option key={o.id} value={o.id}>
          {o.text.slice(0, 70) || o.id}
        </option>
      )),
    [document, data.anchor_id],
  );

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const next: Record<string, unknown> = { ...data };
    const errs: Record<string, string> = {};
    for (const f of fields) {
      if (f.shown && !f.shown(values)) {
        next[f.key] = null;
        continue;
      }
      const raw = values[f.key] ?? "";
      if (!raw.trim()) {
        if (!isOptional(f, values)) errs[f.key] = "Required";
        next[f.key] = null;
        continue;
      }
      if (f.type === "number") {
        const n = parseNumber(raw);
        if (n === null || Number.isNaN(n)) errs[f.key] = "Enter a number";
        else if (f.key === "uncertainty" && n < 0) errs[f.key] = "Cannot be negative";
        else next[f.key] = n;
      } else if (f.type === "numbers") {
        const nums = raw.split(/[;\s]+/).filter(Boolean).map(parseNumber);
        if (nums.length === 0 || nums.some((n) => n === null || Number.isNaN(n))) errs[f.key] = "Enter numbers separated by ;";
        else next[f.key] = nums;
      } else {
        if (f.must && !f.must[0].test(raw.trim())) errs[f.key] = f.must[1];
        next[f.key] = raw.trim();
      }
    }
    // A value left as it was keeps its decimals: counted again from the number alone, 9.30 would lose its zero.
    if (written !== null && values.value !== written) next.decimals = decimalsOf(values.value ?? "");
    if (values.anchor_id !== data.anchor_id) {
      next.anchor_id = values.anchor_id;
      next.source_text = anchorText(document, values.anchor_id);
    }
    setErrors(errs);
    if (Object.keys(errs).length === 0) onSave({ ...item, data: next } as Item);
  };

  return (
    <form onSubmit={submit} aria-label="Edit item" className="space-y-4 px-3 pt-2 pb-3" noValidate>
      <div className="grid grid-cols-2 gap-x-2 gap-y-3">
        {fields.filter((f) => !f.shown || f.shown(values)).map((f) => {
          const id = `${formId}-${f.key}`;
          const err = errors[f.key];
          // The column the item names stays on the list, even one the graph no longer has.
          const options = f.column && columns.length > 0 ? [...new Set(["", ...columns, values[f.key] ?? ""])] : f.options;
          const describedBy = [f.hint && `${id}-hint`, err && `${id}-err`].filter(Boolean).join(" ") || undefined;
          const common = {
            id,
            name: f.key,
            value: values[f.key] ?? "",
            "aria-invalid": err ? true : undefined,
            "aria-describedby": describedBy,
            className:
              "h-9 w-full rounded-lg border border-input bg-well px-2.5 text-sm text-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring aria-invalid:border-sev-error",
          };
          return (
            <div key={f.key} className={f.type === "numbers" || f.key === "expr" ? "col-span-2" : undefined}>
              <label htmlFor={id} className="mb-1.5 block text-[0.8125rem] text-muted-foreground">
                {f.label}
                {isOptional(f, values) && " (optional)"}
              </label>
              {options ? (
                <select {...common} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}>
                  {options.map((o) => (
                    <option key={o} value={o}>
                      {f.column ? o || "Not set" : o.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  {...common}
                  autoComplete="off"
                  spellCheck={false}
                  inputMode={f.type === "text" ? undefined : "decimal"}
                  onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                  className={`${common.className} ${f.type !== "text" || f.key === "expr" ? "tabular" : ""}`}
                />
              )}
              {f.hint && (
                <p id={`${id}-hint`} className="mt-1 text-xs text-faint">
                  {f.hint}
                </p>
              )}
              {err && (
                <p id={`${id}-err`} className="mt-1 text-xs text-sev-error">
                  {err}
                </p>
              )}
            </div>
          );
        })}
        <div className="col-span-2">
          <label htmlFor={`${formId}-anchor`} className="mb-1.5 block text-[0.8125rem] text-muted-foreground">
            Found in
          </label>
          <select
            id={`${formId}-anchor`}
            name="anchor_id"
            value={values.anchor_id}
            onChange={(e) => setValues({ ...values, anchor_id: e.target.value })}
            className="h-9 w-full rounded-lg border border-input bg-well px-2.5 text-sm text-foreground"
          >
            {anchorChoices}
          </select>
        </div>
      </div>
      <div className="flex gap-2">
        <Button type="submit" size="sm">
          Save
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
