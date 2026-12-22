import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

type Answer = [status: number, body: unknown];
type Answers = Record<string, Answer | Answer[]>;

/**
 * Renders the run page with the API answering each address as given: one answer for every request,
 * or a list taken in order whose last answer repeats. Returns how often each address was asked.
 */
function show(answers: Answers, client = new QueryClient()) {
  const asked: Record<string, number> = {};
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      const given = answers[url];
      const list = (Array.isArray(given[0]) ? given : [given]) as Answer[];
      asked[url] = (asked[url] ?? 0) + 1;
      const [status, body] = list[Math.min(asked[url], list.length) - 1];
      // A string stands for a page from a proxy, anything else for the API's JSON.
      return Promise.resolve(new Response(typeof body === "string" ? body : JSON.stringify(body), { status }));
    }),
  );
  render(
    <QueryClientProvider client={client}>
      <RunView />
    </QueryClientProvider>,
  );
  return asked;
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

  it("labels an oversized data file with its own status pill alongside manual entry", async () => {
    failedRun({
      code: "data_file_too_large",
      message: "sensor.csv: The file has more than 10,000 table cells. Enter the claims by hand.",
    });

    expect((await exampleLink()).getAttribute("href")).toBe("/runs/example-pendulum");
    expect(screen.getByRole("heading", { level: 1, name: "Enter the claims by hand" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("sensor.csv");
    await waitFor(() => expect(pill()).toBe("Data file too large"), SOON);
  });
});

const ALL_CLEAR = "Every result LabLint could recompute matches the report.";

describe("RunView when the check found nothing", () => {
  it("says no mistakes were found when everything in the report was read", async () => {
    const graph = { ...bandul.graph, statements: [] };
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, []],
      "/api/v1/runs/run-1/claims": [200, { version: 2, source: "edited", confirmed: true, graph, rejected_items: [] }],
    });

    expect(await screen.findByText(ALL_CLEAR, {}, SOON)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("No mistakes found"), SOON);
  });

  // The report without the two results that are flagged in it.
  const clean = { ...bandul.graph, claims: bandul.graph.claims.filter((c) => bandul.matches.some((m) => m.value === c.value)) };
  // `matches` are the results that came out as stated. An API from before they were kept has no such address.
  const completed = (matches: Answer): Answers => ({
    "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
    "/api/v1/runs/run-1/document": [200, bandul.document],
    "/api/v1/runs/run-1/flags": [200, []],
    "/api/v1/runs/run-1/claims": [200, { version: 1, source: "extracted", confirmed: true, graph: clean, rejected_items: [] }],
    "/api/v1/runs/run-1/matches": matches,
  });

  it("counts the results that were recomputed", async () => {
    show(completed([200, bandul.matches]));

    expect(await screen.findByText("All 4 results LabLint recomputed match the report.", {}, SOON)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("No mistakes found"), SOON);
  });

  it("gives no all-clear when many of the stated results were not recomputed", async () => {
    const claim = { stat: "value", value: 5.9, uncertainty: null, unit: "dB", decimals: 1, anchor_id: "p-9" };
    const rejected_items = [5.9, 6.4].map((value) => ({
      ...{ kind: "claim", reason: "unit", detail: "unit not allowed: 'dB'" },
      item: { ...claim, quantity: "drop", value, source_text: `a drop of ${value} dB` },
    }));
    const claims = { version: 1, source: "extracted", confirmed: true, graph: clean, rejected_items };
    show({ ...completed([200, bandul.matches]), "/api/v1/runs/run-1/claims": [200, claims] });

    expect(await screen.findByText(/^All 4 results .* but 2 more could not be checked/, {}, SOON)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("No issues in what was checked"), SOON);
  });

  it("gives no all-clear when none of the stated results could be recomputed", async () => {
    show(completed([200, []]));

    expect(await screen.findByText(/LabLint found no result it could recompute/, {}, SOON)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("Nothing to check"), SOON);
  });

  it("shows the flags of a run whose list of matches does not load", async () => {
    show(completed([500, { type: "about:blank", title: "Internal Server Error", status: 500 }]));

    expect(await screen.findByText(ALL_CLEAR, {}, SOON)).toBeTruthy();
    expect(screen.queryByText(/could not be loaded/)).toBeNull();
  });

  it("counts a result recomputed from the text as checked", async () => {
    const recomputations = [
      { label: "g", value: 9.81, decimals: 2, unit: "m/s²", expr: "2*1.5/0.553^2", anchor_id: "p-5", source_text: "g = 9.81" },
    ];
    const graph = { version: 1, quantities: [], formulas: [], claims: [], statements: [], recomputations };
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, []],
      "/api/v1/runs/run-1/claims": [200, { version: 1, source: "extracted", confirmed: true, graph, rejected_items: [] }],
    });

    expect(await screen.findByText(ALL_CLEAR, {}, SOON)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("No mistakes found"), SOON);
  });

  it("does not call a report clean when it states no result to check", async () => {
    const graph = { version: 1, quantities: [], formulas: [], claims: [], statements: [], recomputations: [] };
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, []],
      "/api/v1/runs/run-1/claims": [200, { version: 1, source: "extracted", confirmed: true, graph, rejected_items: [] }],
    });

    expect(await screen.findByText(/LabLint found no result it could recompute/, {}, SOON)).toBeTruthy();
    expect(screen.queryByText(ALL_CLEAR)).toBeNull();
    await waitFor(() => expect(pill()).toBe("Nothing to check"), SOON);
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
    await waitFor(() => expect(pill()).toBe("No issues in what was checked"), SOON);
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
    await waitFor(() => expect(pill()).toBe("No issues in what was checked"), SOON);
    expect(screen.queryByText(ALL_CLEAR)).toBeNull();
  });
});

describe("RunView with results", () => {
  it("leads from the status to the flags, which sit below the whole report on a phone", async () => {
    show({
      "/api/v1/runs/run-1": [200, { id: "run-1", status: "completed", created_at: "2026-12-02T03:00:00Z", error: null, editable: false }],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/flags": [200, bandul.flags],
      "/api/v1/runs/run-1/claims": [200, { version: 1, source: "extracted", confirmed: true, graph: bandul.graph, rejected_items: [] }],
    });

    const link = await screen.findByRole("link", { name: `${bandul.flags.length} issues found` }, SOON);
    const heading = await screen.findByRole("heading", { level: 2, name: "Flags" }, SOON);
    expect(link.getAttribute("href")).toBe(`#${heading.id}`);
    expect(screen.getByRole("status").contains(link)).toBe(true);
  });
});

describe("RunView when the run cannot be loaded", () => {
  const RUN = "/api/v1/runs/run-1";
  const extracting: [number, unknown] = [
    200,
    { id: "run-1", status: "extracting", created_at: "2026-12-02T03:00:00Z", error: null, editable: false },
  ];
  const gateway: [number, unknown] = [502, "<html><title>Bad Gateway</title></html>"];

  it("offers to try again when the server does not answer, and goes on once it does", async () => {
    show({ [RUN]: [gateway, extracting] });

    expect(await screen.findByRole("heading", { level: 1, name: "This run could not be loaded" }, SOON)).toBeTruthy();
    expect(screen.getByText("The server is not answering right now. Try again in a moment.")).toBeTruthy();
    // The link may be fine, so this is not a missing run.
    await waitFor(() => expect(pill()).toBe("Load failed"), SOON);

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Checking your report" }, SOON)).toBeTruthy();
    // The pill names the run's own state only once the run has answered.
    await waitFor(() => expect(pill()).toBe("Extracting"), SOON);
  });

  it("calls a run the API does not know missing, with the way to a new check", async () => {
    show({ [RUN]: [404, { type: "about:blank", title: "Not Found", status: 404, detail: "No run with this ID.", code: "run_not_found" }] });

    expect(await screen.findByRole("heading", { level: 1, name: "This run does not exist" }, SOON)).toBeTruthy();
    expect(screen.getByText("No run with this ID.")).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("Not found"), SOON);
    expect(screen.getByRole("link", { name: "Check a report" }).getAttribute("href")).toBe("/check");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("treats an address that is not a run ID as missing too", async () => {
    show({ [RUN]: [422, { type: "about:blank", title: "Unprocessable Entity", status: 422, detail: "The request is not valid.", code: "validation_error" }] });

    expect(await screen.findByRole("heading", { level: 1, name: "This run does not exist" }, SOON)).toBeTruthy();
    expect(screen.getByText("No run has this address. The link may be cut short or mistyped.")).toBeTruthy();
  });

  it("keeps the progress on screen when one poll fails", async () => {
    const asked = show({ [RUN]: [extracting, gateway, extracting] });
    expect(await screen.findByRole("heading", { level: 1, name: "Checking your report" }, SOON)).toBeTruthy();

    // The second answer is the failed poll, two seconds after the first.
    await waitFor(() => expect(asked[RUN]).toBeGreaterThanOrEqual(2), { timeout: 4000 });
    await waitFor(() => expect(pill()).toBe("Reconnecting"), SOON);
    expect(screen.getByRole("heading", { level: 1, name: "Checking your report" })).toBeTruthy();
    expect(screen.queryByText(/could not be loaded/)).toBeNull();

    // Polling goes on, and the third answer puts the run's own state back.
    await waitFor(() => expect(pill()).toBe("Extracting"), { timeout: 4000 });
  }, 12_000);

  const PARTS: Record<string, Answer> = {
    document: [200, bandul.document],
    claims: [200, { version: 1, source: "extracted", confirmed: false, graph: bandul.graph, rejected_items: [] }],
    flags: [200, []],
  };

  it.each([
    ["awaiting_confirmation", "document", "Check what was read"],
    ["awaiting_confirmation", "claims", "Check what was read"],
    ["completed", "document", "Results"],
    ["completed", "flags", "Results"],
    ["completed", "claims", "Results"],
  ])("offers to try again when the %s run's %s does not load, and asks only for that again", async (status, part, next) => {
    const problem = { type: "about:blank", title: "Internal Server Error", status: 500, detail: `The ${part} could not be read.` };
    const answers: Answers = {
      [RUN]: [200, { id: "run-1", status, created_at: "2026-12-02T03:00:00Z", error: null, editable: status !== "completed" }],
    };
    for (const [p, ok] of Object.entries(PARTS)) answers[`${RUN}/${p}`] = p === part ? [[500, problem], ok] : ok;
    // No retries: this is what the page shows once its own retries have run out.
    const asked = show(answers, new QueryClient({ defaultOptions: { queries: { retry: false } } }));

    expect(await screen.findByRole("heading", { level: 1, name: "This run could not be loaded" }, SOON)).toBeTruthy();
    expect(screen.getByText(`The ${part} could not be read.`)).toBeTruthy();
    await waitFor(() => expect(pill()).toBe("Load failed"), SOON);

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { level: 1, name: next }, SOON)).toBeTruthy();
    // What came through the first time is not asked for again.
    expect(asked[`${RUN}/${part}`]).toBe(2);
    expect(asked[`${RUN}/document`]).toBe(part === "document" ? 2 : 1);
  });
});

describe("RunView when saving edited claims is rejected", () => {
  it("shows a 422 save rejection in the sticky confirm bar beside the button", async () => {
    show({
      "/api/v1/runs/run-1": [
        200,
        { id: "run-1", status: "awaiting_confirmation", created_at: "2026-12-02T03:00:00Z", error: null, editable: true },
      ],
      "/api/v1/runs/run-1/document": [200, bandul.document],
      "/api/v1/runs/run-1/claims": [
        [200, { version: 1, source: "extracted", confirmed: false, graph: bandul.graph, rejected_items: [] }],
        [
          422,
          {
            type: "about:blank",
            title: "Unprocessable Entity",
            status: 422,
            detail: "Formula for g could not be read.",
            code: "invalid_formula",
          },
        ],
      ],
    });

    const confirm = await screen.findByRole("button", { name: "Looks right, check the numbers" }, SOON);
    fireEvent.click(confirm);

    const alert = await screen.findByRole("alert", {}, SOON);
    expect(alert.textContent).toBe("Formula for g could not be read.");
    expect(confirm.parentElement?.contains(alert)).toBe(true);
  });
});
