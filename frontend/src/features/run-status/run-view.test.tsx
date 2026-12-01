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

/** Renders a run the API reports as failed with `error` after its report was read (so it stays editable). */
function failedRun(error: { code: string; message: string }) {
  const answers: Record<string, [status: number, body: unknown]> = {
    "/api/v1/runs/run-1": [200, { id: "run-1", status: "failed", created_at: "2026-12-02T03:00:00Z", error, editable: true }],
    "/api/v1/runs/run-1/document": [200, bandul.document],
    // Nothing was extracted and nothing was saved yet.
    "/api/v1/runs/run-1/claims": [409, { type: "about:blank", title: "Conflict", status: 409, code: "not_ready" }],
  };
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

    expect(await screen.findByRole("heading", { level: 1, name: "Today's free AI quota is used up" }, SOON)).toBeTruthy();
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
