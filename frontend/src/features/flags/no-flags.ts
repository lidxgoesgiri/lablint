import type { Claims, Match } from "@/lib/api/types";
import { hasResults } from "@/features/claim-review/items";

const CLEAR = "No mistakes found";
const PARTLY = "No issues in what was checked";

/**
 * What a run without flags may say, on the page, in its status and in the export. No flag is an
 * all-clear only when something was recomputed and no more than one stated result in five was not.
 * `unchecked` is how many were not. A run whose matches were not kept goes by what was left out of it.
 */
export function noFlags(
  claims?: Claims,
  matches?: Match[] | null,
  unchecked = 0,
): { clear: boolean; label: string; text: string } {
  if (!matches && claims?.rejected.length) {
    return {
      clear: false,
      label: PARTLY,
      text: "Nothing was flagged in what LabLint could read. Part of the report was not read safely, so this is not an all-clear.",
    };
  }
  if (matches ? !matches.length : claims && !hasResults(claims.graph)) {
    return {
      clear: false,
      label: "Nothing to check",
      text: "LabLint found no result it could recompute in this report. It recomputes values, statistics, fits and percent errors that the report states next to its data.",
    };
  }
  if (!matches) return { clear: true, label: CLEAR, text: "Every result LabLint could recompute matches the report." };
  const all =
    matches.length === 1
      ? "The one result LabLint recomputed matches the report"
      : `All ${matches.length} results LabLint recomputed match the report`;
  if (unchecked > matches.length / 4) {
    return { clear: false, label: PARTLY, text: `${all}, but ${unchecked} more could not be checked, so this is not an all-clear.` };
  }
  return { clear: true, label: CLEAR, text: `${all}.${unchecked ? ` ${unchecked} more could not be checked.` : ""}` };
}
