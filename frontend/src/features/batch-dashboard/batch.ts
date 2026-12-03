import type { Severity } from "@/lib/api/types";

/** A check or fingerprint code with the reports that carry it (backend/src/lablint/services/batch.py). */
export type CodeCount = { code: string; flags: number; report_ids: string[] };

/** One flag of a report, cut down to what the dashboard shows. `fingerprint` is set only for a named mistake. */
export type FlagDigest = { check: string; severity: Severity; fingerprint: string | null };

/** The seeded demo batch, as backend/scripts/seed_demo_batch.py writes it. */
export type Batch = {
  id: string;
  synthetic: boolean;
  lab: string;
  engine_version: string;
  reports: { id: string; file: string; flags: FlagDigest[] }[];
  summary: {
    reports: number;
    flagged: number;
    flags: number;
    severity: Record<Severity, number>;
    checks: CodeCount[];
    fingerprints: CodeCount[];
  };
};
