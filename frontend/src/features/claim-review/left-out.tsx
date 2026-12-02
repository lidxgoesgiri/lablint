import { CircleAlert } from "lucide-react";
import type { RejectedItem } from "@/lib/api/types";

const KIND: Record<RejectedItem["kind"], string> = {
  quantity: "Quantity",
  formula: "Formula",
  claim: "Claim",
  statement: "Statement",
};

// The API's reason codes in a student's words. Its own detail is shown next to it: it names the item.
const WHY: Record<RejectedItem["reason"], string> = {
  ambiguous_number: "A number here can be read two ways, for example 1.200 as 1.2 or as 1200.",
  number: "A number given for it is not written at that place in the report.",
  anchor: "Its place in the report could not be found.",
  formula: "The formula uses something that was not read, or a form the engine does not know.",
  unit: "Its unit is not one the engine knows.",
  duplicate: "It repeats a name that is already taken.",
  schema: "It breaks a rule for this kind of item.",
};

/**
 * What the API's validators kept away from the engine. Without this list a report whose numbers
 * could not be read safely would come back as "nothing wrong", with nothing checked.
 */
export function LeftOut({ items, done }: { items: RejectedItem[]; done?: boolean }) {
  if (items.length === 0) return null;
  return (
    <section aria-labelledby="left-out-heading" className="rounded-2xl border border-dashed border-border-strong p-4 text-sm">
      <h3 id="left-out-heading" className="flex items-center gap-2 font-sans text-sm font-medium tracking-normal">
        <CircleAlert aria-hidden className="size-4 shrink-0 text-sev-warning" />
        {items.length} {items.length === 1 ? "item" : "items"} left out of the check
      </h3>
      <p className="mt-2 leading-relaxed text-muted-foreground">
        {done
          ? "LabLint found these in the report but could not read them safely, so the engine did not check them."
          : "LabLint found these in the report but could not read them safely, so the engine will not check them. Add the ones that matter by hand below."}
      </p>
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
