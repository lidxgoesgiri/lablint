import { expect, it } from "vitest";
import batch from "./fixtures/demo-batch.json";
import { batchRunId, seededRun } from "./runs";

it("has the seeded result view of every report in the batch, and it is that report's own", async () => {
  expect(batch.reports).toHaveLength(20);
  for (const report of batch.reports) {
    const load = seededRun(batchRunId(report.id));
    const run = (await load?.())?.default as { id: string; flags: { check: string }[] } | undefined;

    expect(run?.id).toBe(report.id);
    expect(run?.flags.map((flag) => flag.check)).toEqual(report.flags.map((flag) => flag.check));
  }
});

it("knows no run outside the batch", () => {
  for (const id of ["demo-batch-bandul-21", "demo-batch-", "demo-batch-constructor", "bandul-01", "example-pendulum"]) {
    expect(seededRun(id)).toBeUndefined();
  }
});
