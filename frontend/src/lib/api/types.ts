// Shapes from docs contracts v1 (document model, claim graph, flag) and PRD 14 (runs API).
// Replace with types generated into schema.d.ts once runs-api lands.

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
  decimals?: number | null;
  anchor_id: string;
  source_text: string;
  x?: string | null;
  y?: string | null;
};

export type Statement = {
  kind: StatementKind;
  quantity: string;
  reference: string;
  anchor_id: string;
  source_text: string;
};

export type ClaimGraph = {
  version: number;
  quantities: Quantity[];
  formulas: Formula[];
  claims: Claim[];
  statements: Statement[];
};

export type Severity = "error" | "warning" | "info";
export type Measured = { value: number; uncertainty: number | null; unit: string | null };
export type Fingerprint = { code: string; confidence: "likely" | "possible" | "unclassified"; reproduced?: number | null };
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

export type RunStatus =
  | "uploaded"
  | "ingesting"
  | "extracting"
  | "awaiting_confirmation"
  | "computing"
  | "completed"
  | "failed";

export type Problem = { type: string; title: string; status: number; detail?: string; code?: string };

export type Run = {
  id: string;
  status: RunStatus;
  lab: string;
  created_at: string;
  error?: Problem | null;
};

export type Lab = { id: string; title: string };

export type UploadSlot = { id: string; upload_url: string };

export type CreatedSubmission = { id: string; run_id: string };
