"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import type { DocumentModel } from "@/lib/api/types";
import { anchorOptions, anchorText, decimalsOf, parseNumber, type Item, type ItemKind } from "./items";

type Field = {
  key: string;
  label: string;
  type: "text" | "number" | "numbers" | "select";
  options?: string[];
  optional?: boolean;
  hint?: string;
};

const FIELDS: Record<ItemKind, Field[]> = {
  quantities: [
    { key: "name", label: "Name", type: "text" },
    { key: "kind", label: "Kind", type: "select", options: ["constant", "data_column", "derived"] },
    { key: "unit", label: "Unit", type: "text", optional: true },
    { key: "value", label: "Value", type: "number", optional: true },
    { key: "uncertainty", label: "Uncertainty", type: "number", optional: true },
    { key: "values", label: "Values", type: "numbers", optional: true, hint: "Separate with ; or spaces" },
  ],
  formulas: [
    { key: "target", label: "Target", type: "text" },
    { key: "expr", label: "Expression", type: "text", hint: "+ - * / ^, brackets, sqrt, sin, cos, ln, pi…" },
  ],
  claims: [
    { key: "quantity", label: "Quantity", type: "text" },
    {
      key: "stat",
      label: "Statistic",
      type: "select",
      options: ["value", "mean", "sd", "se", "n", "slope", "intercept", "r2", "percent_error"],
    },
    { key: "value", label: "Value", type: "number", hint: "As written in the report" },
    { key: "uncertainty", label: "Uncertainty", type: "number", optional: true },
    { key: "unit", label: "Unit", type: "text", optional: true },
  ],
  statements: [
    { key: "kind", label: "Kind", type: "select", options: ["agrees", "disagrees", "percent_error_only"] },
    { key: "quantity", label: "Quantity", type: "text" },
    { key: "reference", label: "Reference", type: "text" },
  ],
};

function toText(value: unknown): string {
  if (value == null) return "";
  if (Array.isArray(value)) return value.join("; ");
  return String(value);
}

type Props = {
  item: Item;
  document: DocumentModel;
  onSave: (item: Item) => void;
  onCancel: () => void;
};

/** Inline form to correct one extracted item (FR-CF-2). */
export function ItemEditor({ item, document, onSave, onCancel }: Props) {
  const fields = FIELDS[item.kind];
  const data = item.data as Record<string, unknown>;
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries([...fields.map((f) => [f.key, toText(data[f.key])]), ["anchor_id", String(data.anchor_id ?? "")]]),
  );
  const [errors, setErrors] = useState<Record<string, string>>({});
  const formId = useId();

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const next: Record<string, unknown> = { ...data };
    const errs: Record<string, string> = {};
    for (const f of fields) {
      const raw = values[f.key] ?? "";
      if (!raw.trim()) {
        if (!f.optional) errs[f.key] = "Required";
        next[f.key] = null;
        continue;
      }
      if (f.type === "number") {
        const n = parseNumber(raw);
        if (n === null || Number.isNaN(n)) errs[f.key] = "Enter a number";
        else next[f.key] = n;
      } else if (f.type === "numbers") {
        const nums = raw.split(/[;\s]+/).filter(Boolean).map(parseNumber);
        if (nums.some((n) => n === null || Number.isNaN(n))) errs[f.key] = "Enter numbers separated by ;";
        else next[f.key] = nums;
      } else {
        next[f.key] = raw.trim();
      }
    }
    if (item.kind === "claims") next.decimals = decimalsOf(values.value ?? "");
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
        {fields.map((f) => {
          const id = `${formId}-${f.key}`;
          const err = errors[f.key];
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
                {f.optional && " (optional)"}
              </label>
              {f.type === "select" ? (
                <select {...common} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}>
                  {f.options?.map((o) => (
                    <option key={o} value={o}>
                      {o.replaceAll("_", " ")}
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
            {anchorOptions(document).map((o) => (
              <option key={o.id} value={o.id}>
                {o.text.slice(0, 70) || o.id}
              </option>
            ))}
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
