// The result view of every report in the demo batch: engine output written ahead of time by
// backend/scripts/seed_demo_batch.py, so opening one needs neither the API nor a model.

type SeededRun = { document: unknown; graph: unknown; flags: unknown; matches: unknown };

// One import() per report, spelled out: the bundler then gives each report its own chunk and a
// result view downloads that one only. import.meta.glob would put all 20 on every page's first load.
const RUNS: Record<string, () => Promise<{ default: SeededRun }>> = {
  "bandul-01": () => import("./fixtures/runs/bandul-01.json"),
  "bandul-02": () => import("./fixtures/runs/bandul-02.json"),
  "bandul-03": () => import("./fixtures/runs/bandul-03.json"),
  "bandul-04": () => import("./fixtures/runs/bandul-04.json"),
  "bandul-05": () => import("./fixtures/runs/bandul-05.json"),
  "bandul-06": () => import("./fixtures/runs/bandul-06.json"),
  "bandul-07": () => import("./fixtures/runs/bandul-07.json"),
  "bandul-08": () => import("./fixtures/runs/bandul-08.json"),
  "bandul-09": () => import("./fixtures/runs/bandul-09.json"),
  "bandul-10": () => import("./fixtures/runs/bandul-10.json"),
  "bandul-11": () => import("./fixtures/runs/bandul-11.json"),
  "bandul-12": () => import("./fixtures/runs/bandul-12.json"),
  "bandul-13": () => import("./fixtures/runs/bandul-13.json"),
  "bandul-14": () => import("./fixtures/runs/bandul-14.json"),
  "bandul-15": () => import("./fixtures/runs/bandul-15.json"),
  "bandul-16": () => import("./fixtures/runs/bandul-16.json"),
  "bandul-17": () => import("./fixtures/runs/bandul-17.json"),
  "bandul-18": () => import("./fixtures/runs/bandul-18.json"),
  "bandul-19": () => import("./fixtures/runs/bandul-19.json"),
  "bandul-20": () => import("./fixtures/runs/bandul-20.json"),
};
const PREFIX = "demo-batch-";

/** The run ID under which the runs API serves a report of the demo batch. */
export const batchRunId = (reportId: string) => PREFIX + reportId;

/** Loads the seeded run behind `runId`. Undefined when the ID names no report of the demo batch. */
export function seededRun(runId: string): (() => Promise<{ default: SeededRun }>) | undefined {
  return runId.startsWith(PREFIX) && Object.hasOwn(RUNS, runId.slice(PREFIX.length))
    ? RUNS[runId.slice(PREFIX.length)]
    : undefined;
}
