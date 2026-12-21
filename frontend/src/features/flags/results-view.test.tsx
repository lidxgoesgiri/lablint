import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { bandul } from "@/features/landing/data";
import { ResultsView } from "./results-view";

const view = () =>
  render(<ResultsView document={bandul.document} flags={bandul.flags} claims={{ graph: bandul.graph, rejected: [] }} />);

beforeEach(() => {
  Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ResultsView feedback export", () => {
  it("copies the feedback as Markdown", async () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: "Copy feedback" }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledTimes(1));
    const md = vi.mocked(navigator.clipboard.writeText).mock.calls[0][0];
    expect(md.startsWith("# LabLint feedback: demo-bandul.docx")).toBe(true);
    expect(await screen.findByRole("button", { name: "Copied" })).toBeTruthy();
  });

  it("says so when there is no clipboard to copy the feedback to", async () => {
    // A page served over plain http has none.
    Object.assign(navigator, { clipboard: undefined });
    view();
    fireEvent.click(screen.getByRole("button", { name: "Copy feedback" }));
    expect(await screen.findByRole("button", { name: "Copy failed" })).toBeTruthy();
    expect(screen.getByText("Copy failed", { selector: "[aria-live]" })).toBeTruthy();
  });

  it("downloads the feedback as a Markdown file named after the report", () => {
    vi.useFakeTimers();
    const createObjectURL = vi.fn(() => "blob:feedback");
    const revokeObjectURL = vi.fn();
    Object.assign(URL, { createObjectURL, revokeObjectURL });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    view();
    fireEvent.click(screen.getByRole("button", { name: "Download .md" }));
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    expect(click.mock.contexts[0]).toMatchObject({ download: "demo-bandul-feedback.md" });
    // Safari reads the file after the click returns: the URL must outlive the next task.
    vi.advanceTimersByTime(1000);
    expect(revokeObjectURL).not.toHaveBeenCalled();
    vi.advanceTimersByTime(60_000);
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:feedback");
    vi.useRealTimers();
  });

  it("opens the print dialog", () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    view();
    fireEvent.click(screen.getByRole("button", { name: "Print / PDF" }));
    expect(print).toHaveBeenCalledTimes(1);
  });

  it("prints a report with every flag opened, and only while printing", () => {
    const { container } = view();
    expect(container.querySelector(".print-report")).toBeNull();
    // What the browser does around window.print() and around its own Print menu.
    act(() => void window.dispatchEvent(new Event("beforeprint")));
    const report = container.querySelector(".print-report");
    expect(report?.querySelectorAll("ol")).toHaveLength(bandul.flags.length);
    expect(report?.textContent).toContain("LabLint feedback: demo-bandul.docx");
    act(() => void window.dispatchEvent(new Event("afterprint")));
    expect(container.querySelector(".print-report")).toBeNull();
  });
});
