import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { bandul } from "@/features/landing/data";
import { RunView } from "./run-view";

// The page talks to the API here, so what it shows is decided by what the API answers.
vi.hoisted(() => vi.stubEnv("NEXT_PUBLIC_API_MOCK", "false"));
vi.mock("next/navigation", () => ({ useParams: () => ({ id: "run-1" }) }));

beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
  window.matchMedia = vi.fn().mockReturnValue({ matches: true }) as never;
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
afterAll(() => vi.unstubAllEnvs());

type Answers = Record<string, [status: number, body: unknown]>;

/** Renders the run page with the API answering each address as given. */
function show(answers: Answers) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      const [status, body] = answers[url];
      return Promise.resolve(new Response(JSON.stringify(body), { status }));
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RunView />
    </QueryClientProvider>,
  );
}

/** A run the API reports as failed with `error` after its report was read (so it stays editable). */
function failedRun(error: { code: string; message: string }) {
  show({
    "/api/v1/runs/run-1": [200, { id: "run-1", status: "failed", created_at: "2026-12-02T03:00:00Z", error, editable: true }],
    "/api/v1/runs/run-1/document": [200, bandul.document],
    // Nothing was extracted and nothing was saved yet.
    "/api/v1/runs/run-1/claims": [409, { type: "about:blank", title: "Conflict", status: 409, code: "not_ready" }],
  });
}

// The screen arrives after three answers and after the progress view has animated out.
const SOON = { timeout: 3000 };
const pill = () => screen.getByRole("status").textContent;
const exampleLink = () => screen.findByRole("link", { name: "Open the example report" }, SOON);

describe("RunView when the report was read but not extracted", () => {
  it("shows a used-up daily quota as a calm notice that leads to the example report", async () => {
    failedRun({
      code: "quota_exhausted",
      message: "Today's extraction quota is used up. Try again tomorrow, or enter the claims by hand.",
    });

    expect(await screen.findByRole("heading", { level: 1, name: "Today's AI quota is used up" }, SOON)).toBeTruthy();
    expect((await exampleLink()).getAttribute("href")).toBe("/runs/example-pendulum");
    // Nobody did anything wrong: no alert, and the pill does not call it a failure.
    expect(screen.queryByRole("alert")).toBeNull();
    await waitFor(() => expect(pill()).toBe("Daily limit reached"), SOON);
    // The report itself was read, so its numbers can still be entered and checked.
    expect(screen.getByRole("button", { name: "Add item" })).toBeTruthy();
  });

  it("offers the example report next to manual entry when extraction failed", async () => {
    failedRun({ code: "extraction_failed", message: "Extraction failed. Try again, or enter the claims by hand." });

    expect((await exampleLink()).getAttribute("href")).toBe("/runs/example-pendulum");
    // Still reported as the error it is.
    expect(screen.getByRole("heading", { level: 1, name: "Enter the claims by hand" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toBe("Extraction failed. Try again, or enter the claims by hand.");
    await waitFor(() => expect(pill()).toBe("Extraction failed"), SOON);
  });
});

const ALL_CLEAR = "Every claim LabLint could recompute matches what you wrote.";

describe("RunView when the check found nothing", () => {
  it("calls it an all-clear when everything in the report was read", async () => {
    const graph = { version: 1, quantities: [], formulas: [], claims: [], statements: [] };
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, []],
      "/api/v1/runs/run-1/claims": [200, { version: 2, source: "edited", confirmed: true, graph, rejected_items: [] }],
    });

    expect(await screen.findByText(ALL_CLEAR, {}, SOON)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("All numbers check out"), SOON);
  });

  it("does not call it an all-clear while items of the report were left out", async () => {
    const graph = { version: 1, quantities: [], formulas: [], claims: [], statements: [] };
    const rejected_items = [
      { kind: "quantity", reason: "ambiguous_number", detail: "L 1.2 can be read two ways", item: { name: "L", source_text: "L = 1.200 m" } },
      { kind: "formula", reason: "formula", detail: "undefined: L, T", item: { target: "g", source_text: "g = 4·pi²·L / T²" } },
    ];
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, []],
      "/api/v1/runs/run-1/claims": [200, { version: 2, source: "edited", confirmed: true, graph, rejected_items }],
    });

    const leftOut = await screen.findByRole("region", { name: "2 items left out of the check" }, SOON);
    expect(leftOut.textContent).toContain("did not check them");
    await waitFor(() => expect(pill()).toBe("No issues in what was read"), SOON);
    // The panel must not promise more than the pill: with nothing recomputed, a green tick is false.
    expect(screen.queryByText(ALL_CLEAR)).toBeNull();
    expect(screen.getByText(/so this is not an all-clear/)).toBeTruthy();
  });

  it("does not count a column kept without its uncertainty as left out", async () => {
    const T = { name: "T", kind: "data_column", unit: "s", values: [2.19, 2.21], anchor_id: "t-1", source_text: "T (s)" };
    const graph = { version: 1, quantities: [T], formulas: [], claims: [], statements: [] };
    const rejected_items = [
      {
        kind: "quantity",
        reason: "number",
        detail: "uncertainty 0.006 is not written at the anchor; T is kept without it",
        item: { ...T, uncertainty: 0.006 },
      },
    ];
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, []],
      "/api/v1/runs/run-1/claims": [200, { version: 2, source: "edited", confirmed: true, graph, rejected_items }],
    });

    const kept = await screen.findByRole("region", { name: "1 item kept without a number" }, SOON);
    expect(kept.textContent).toContain("Checked, but without a number");
    expect(screen.queryByRole("region", { name: /left out of the check/ })).toBeNull();
    // One number was still not read, so it is not an all-clear either.
    await waitFor(() => expect(pill()).toBe("No issues in what was read"), SOON);
    expect(screen.queryByText(ALL_CLEAR)).toBeNull();
  });
});
