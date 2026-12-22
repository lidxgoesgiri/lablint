import { seededRun } from "@/features/batch-dashboard/runs";
import bandul from "@/features/landing/fixtures/demo-bandul.json";
import ohm from "@/features/landing/fixtures/demo-ohm.json";
import type { RunsApi } from "./runs";
import { ApiError } from "./runs-http";
import type { ClaimGraph, DocumentModel, Flag, Lab, Match, Run, RunStatus } from "./types";

// A typed fake of the runs API (PRD 14). Every document, claim graph and flag comes from engine
// output on the synthetic showcase reports (backend/scripts/export_demo_fixtures.py). The uploaded
// file is not read: the run always shows the showcase report of the chosen lab.

type Fixture = { document: unknown; graph: unknown; flags: unknown; matches: unknown };
const FIXTURES: Record<string, Fixture> = { pendulum: bandul, ohms_law: ohm };
const LABS: Lab[] = [
  { id: "pendulum", title: "Simple pendulum" },
  { id: "ohms_law", title: "Ohm's law" },
  { id: "density", title: "Density" },
  { id: "general", title: "General physics lab" },
];

/** Seeded completed run behind "See an example". */
export const EXAMPLE_RUN_ID = "example-pendulum";

/** Runs that ship with the app as engine output: the example and every report of the demo batch. */
export const isSeeded = (id: string) => id === EXAMPLE_RUN_ID || seededRun(id) !== undefined;

type MockRun = {
  id: string;
  lab: string;
  createdAt: number;
  confirmedAt: number | null;
  graph: ClaimGraph | null;
};

const KEY = "lablint.mock-runs";
// Simulated pipeline timing, in ms after creation or confirmation.
const INGEST_AT = 600;
const EXTRACT_AT = 1500;
const REVIEW_AT = 3200;
const COMPUTE_FOR = 1800;

function load(): Record<string, MockRun> {
  if (typeof sessionStorage === "undefined") return {};
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "{}") as Record<string, MockRun>;
  } catch {
    return {};
  }
}

function save(runs: Record<string, MockRun>) {
  sessionStorage.setItem(KEY, JSON.stringify(runs));
}

// The API's answer for an unknown run, so the run page tells it from a load that failed.
const notFound = (detail: string) =>
  new ApiError({ type: "about:blank", title: "Not Found", status: 404, detail, code: "run_not_found" });

function find(id: string): MockRun {
  if (isSeeded(id)) return { id, lab: "pendulum", createdAt: 0, confirmedAt: 0, graph: null };
  const found = load()[id];
  if (!found) throw notFound("Run not found. Demo runs only live in the browser tab that created them.");
  return found;
}

export function statusOf(run: Pick<MockRun, "createdAt" | "confirmedAt">, now = Date.now()): RunStatus {
  if (run.confirmedAt !== null) return now - run.confirmedAt < COMPUTE_FOR ? "computing" : "completed";
  const age = now - run.createdAt;
  if (age < INGEST_AT) return "uploaded";
  if (age < EXTRACT_AT) return "ingesting";
  if (age < REVIEW_AT) return "extracting";
  return "awaiting_confirmation";
}

function toRun(r: MockRun): Run {
  const status = statusOf(r);
  return {
    id: r.id,
    status,
    created_at: new Date(r.createdAt).toISOString(),
    error: null,
    editable: status === "awaiting_confirmation",
  };
}

const fixture = async (r: MockRun): Promise<Fixture> =>
  (await seededRun(r.id)?.())?.default ?? FIXTURES[r.lab] ?? bandul;
const clone = <T,>(value: unknown): T => structuredClone(value) as T;
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function mutate(id: string, change: (r: MockRun) => void): MockRun {
  const runs = load();
  const found = runs[id];
  if (!found) throw notFound("Run not found.");
  change(found);
  save(runs);
  return found;
}

export const mockRunsApi: RunsApi = {
  async wake() {
    return true;
  },
  async listLabs() {
    return LABS;
  },
  // The fake reads nothing, so the choice changes nothing here: it only shows the picker.
  async listModels() {
    return [
      { id: "deepseek-v4-flash", name: "deepseek-v4-flash", recommended: true },
      { id: "baidu/ernie-5.5-flash-preview:free", name: "ernie-5.5-flash-preview", recommended: false },
    ];
  },
  async upload(_file, onProgress) {
    for (let i = 1; i <= 5; i++) {
      await wait(80);
      onProgress?.(i / 5);
    }
    return `upl_${crypto.randomUUID()}`;
  },
  async createSubmission({ uploadIds, lab, consent }) {
    if (!consent) throw new Error("Privacy consent is required.");
    if (uploadIds.length === 0) throw new Error("Upload a report first.");
    const id = crypto.randomUUID();
    const runs = load();
    runs[id] = { id, lab, createdAt: Date.now(), confirmedAt: null, graph: null };
    save(runs);
    return { submission_id: crypto.randomUUID(), run_id: id };
  },
  async getRun(id) {
    return toRun(find(id));
  },
  async getDocument(id) {
    const doc = clone<DocumentModel>((await fixture(find(id))).document);
    if (id === EXAMPLE_RUN_ID) doc.source.filename = "demo-pendulum.docx";
    return doc;
  },
  async getClaims(id) {
    const r = find(id);
    return { graph: clone<ClaimGraph>(r.graph ?? (await fixture(r)).graph), rejected: [] };
  },
  async saveClaims(id, graph) {
    mutate(id, (r) => {
      r.graph = graph;
    });
    return graph;
  },
  async confirm(id) {
    const r = mutate(id, (r) => {
      if (statusOf(r) !== "awaiting_confirmation") throw new Error("Run is not awaiting confirmation.");
      r.confirmedAt = Date.now();
    });
    return toRun(r);
  },
  async getFlags(id) {
    const r = find(id);
    // The fake cannot run the engine, so edits on the confirmation screen do not change these.
    return statusOf(r) === "completed" ? clone<Flag[]>((await fixture(r)).flags) : [];
  },
  async getMatches(id) {
    const r = find(id);
    return statusOf(r) === "completed" ? clone<Match[]>((await fixture(r)).matches) : [];
  },
};
