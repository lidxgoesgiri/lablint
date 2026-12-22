// Run, lab and submission shapes come from the generated OpenAPI schema, so they cannot drift.
// The document model, claim graph and flag are still written by hand from contracts v1;
// shortcut: switch those to the generated types when the app moves to the typed client.
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Cell = { id: string; text: string; unit?: string; formula?: string };

export type DocElement =
  | {
      id: string;
      type: "paragraph" | "line" | "equation";
      text: string;
      page?: number;
      bbox?: [number, number, number, number];
    }
  | { id: string; type: "table"; rows: Cell[][]; page?: number; bbox?: [number, number, number, number] };

export type DocumentModel = {
  version: number;
  source: { kind: "docx" | "pdf" | "xlsx" | "csv"; filename: string; sha256: string; pages?: number };
  locale: string;
  elements: DocElement[];
};

export type QuantityKind = "data_column" | "constant" | "derived";
export type Stat = "value" | "mean" | "sd" | "se" | "n" | "slope" | "intercept" | "r2" | "percent_error";
export type StatementKind = "agrees" | "disagrees" | "percent_error_only";

export type Quantity = {
  name: string;
  kind: QuantityKind;
  unit: string | null;
  values?: number[] | null;
  value?: number | null;
  uncertainty?: number | null;
  anchor_id: string;
  source_text: string;
};

export type Formula = { target: string; expr: string; anchor_id: string; source_text: string };

export type Claim = {
  quantity: string;
  stat: Stat;
  value: number;
  uncertainty?: number | null;
  unit?: string | null;
  decimals: number;
  anchor_id: string;
  source_text: string;
  x?: string | null;
  y?: string | null;
};

export type Statement = {
  kind: StatementKind;
  quantity: string;
  reference: string | null;
  anchor_id: string;
  source_text: string;
};

/** A result with the arithmetic on the report's own numbers that gives it, for the engine to compute. */
export type Recomputation = Schemas["Recomputation"];

export type ClaimGraph = {
  version: number;
  quantities: Quantity[];
  formulas: Formula[];
  claims: Claim[];
  statements: Statement[];
  /** Missing in graphs that are written by hand. */
  recomputations?: Recomputation[];
};

export type Severity = "error" | "warning" | "info";
/** `value` is null where the engine has no single number to give, such as the expected mean of H-03. */
export type Measured = { value: number | null; uncertainty: number | null; unit: string | null };
/** `code` is missing when no known mistake reproduces the number ("unclassified"). */
export type Fingerprint = { code?: string | null; confidence: "likely" | "possible" | "unclassified"; reproduced?: number | null };
export type TraceStep = { step: string } & Record<string, unknown>;

export type Flag = {
  id: string;
  check: string;
  severity: Severity;
  anchor: { id: string; kind?: string | null; span?: [number, number] | null };
  quantity: string | null;
  reported: Measured | null;
  expected: Measured | null;
  trace: TraceStep[];
  fingerprint: Fingerprint | null;
  alternatives: Fingerprint[];
  explanation_key: string;
  explanation: string;
};

/** A result that comes out as the report states it. `exact` is false when only rounding on the way explains it. */
export type Match = Schemas["Match"];

export type RunStatus = Schemas["RunOut"]["status"];

export type Problem = { type: string; title: string; status: number; detail?: string; code?: string };

export type RejectedItem = Schemas["RejectedItem"];

/** A run's claims as the API holds them: the graph the engine gets, and what its validators kept out of it. */
export type Claims = { graph: ClaimGraph; rejected: RejectedItem[] };

export type Run = Pick<Schemas["RunOut"], "id" | "status" | "created_at" | "error" | "editable">;

export type Lab = Schemas["LabOut"];

/** A model the visitor may pick to read the report. `name` is the model's own name. */
export type Model = Schemas["ModelOut"];

export type CreatedSubmission = Schemas["SubmissionCreated"];
