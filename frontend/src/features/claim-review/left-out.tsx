import { CircleAlert } from "lucide-react";
import type { ClaimGraph, RejectedItem } from "@/lib/api/types";

export const KIND: Record<RejectedItem["kind"], string> = {
  quantity: "Quantity",
  formula: "Formula",
  claim: "Claim",
  statement: "Statement",
};

// The API's reason codes in a student's words. Its own detail is shown next to it: it names the item.
export const WHY: Record<RejectedItem["reason"], string> = {
  ambiguous_number: "A number here can be read two ways, for example 1.200 as 1.2 or as 1200.",
  number: "A number given for it is not written at that place in the report.",
  anchor: "Its place in the report could not be found.",
  formula: "The formula uses something that was not read, or a form the engine does not know.",
  misfit: "The formula read for these table cells does not give the numbers in them, so they were not checked.",
  unit: "Its unit is not one the engine knows.",
  duplicate: "It repeats a name that is already taken.",
  schema: "It breaks a rule for this kind of item.",
};

const count = (n: number) => `${n} ${n === 1 ? "item" : "items"}`;

/** Splits what the validators kept out into items left out of the check and columns kept without a number. */
export function splitLeftOut(items: RejectedItem[], graph: ClaimGraph) {
  // A data column whose uncertainty could not be vouched for stays in the graph without it, and
  // is still listed by the API. It is checked, so it must not be counted as left out.
  const names = new Set(graph.quantities.map((q) => q.name));
  const isKept = (r: RejectedItem) => r.kind === "quantity" && typeof r.item.name === "string" && names.has(r.item.name);
  return { out: items.filter((r) => !isKept(r)), kept: items.filter(isKept) };
}

/**
 * What the API's validators kept away from the engine. Without this list a report whose numbers
 * could not be read safely would come back as "nothing wrong", with nothing checked.
 * `graph` is the one the API sent with these items: it tells what was dropped from what was trimmed.
 */
export function LeftOut({ items, graph, done }: { items: RejectedItem[]; graph: ClaimGraph; done?: boolean }) {
  const { out, kept } = splitLeftOut(items, graph);
  if (items.length === 0) return null;
  return (
    <div className="space-y-4">
      <Group
        id="left-out"
        title={`${count(out.length)} left out of the check`}
        note={
          done
            ? "LabLint found these in the report but could not read them safely, so the engine did not check them."
            : "LabLint found these in the report but could not read them safely, so the engine will not check them. Add the ones that matter by hand below."
        }
        items={out}
      />
      <Group
        id="kept"
        title={`${count(kept.length)} kept without a number`}
        note={
          done
            ? "Checked, but without a number that could not be read safely."
            : "In the check, but without a number that could not be read safely. Add the number by hand if it matters."
        }
        items={kept}
      />
    </div>
  );
}

function Group({ id, title, note, items }: { id: string; title: string; note: string; items: RejectedItem[] }) {
  if (items.length === 0) return null;
  return (
    <section aria-labelledby={`${id}-heading`} className="rounded-2xl border border-dashed border-border-strong p-4 text-sm">
      <h3 id={`${id}-heading`} className="flex items-center gap-2 font-sans text-sm font-medium tracking-normal">
        <CircleAlert aria-hidden className="size-4 shrink-0 text-sev-warning" />
        {title}
      </h3>
      <p className="mt-2 leading-relaxed text-muted-foreground">{note}</p>
      <ul className="mt-3 space-y-3">
        {items.map((rejected, index) => {
          const quote = rejected.item.source_text;
          return (
            <li key={index} className="min-w-0">
              <p className="break-words">
                <span className="text-muted-foreground">{KIND[rejected.kind]}</span>
                {typeof quote === "string" && (
                  <>
                    {" "}
                    <q translate="no">{quote}</q>
                  </>
                )}
              </p>
              <p className="mt-0.5 leading-relaxed text-muted-foreground">{WHY[rejected.reason] ?? rejected.detail}</p>
              <p translate="no" className="tabular mt-0.5 text-xs break-words text-faint">
                {rejected.detail}
              </p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
