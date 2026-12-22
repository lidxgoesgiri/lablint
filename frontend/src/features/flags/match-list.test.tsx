import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DocumentModel, Match } from "@/lib/api/types";
import { MatchList, UncheckedList } from "./match-list";

const doc: DocumentModel = {
  version: 1,
  source: { kind: "docx", filename: "report.docx", sha256: "x" },
  locale: "en",
  elements: [
    { id: "p-1", type: "paragraph", text: "T = 2.026 s and c = 818 J/(kg K)" },
    {
      id: "t-1",
      type: "table",
      rows: [
        [{ id: "t-1:r0:c0", text: "Mass of ice (g)" }],
        [{ id: "t-1:r1:c0", text: "38.9" }],
        [{ id: "t-1:r2:c0", text: "41.2" }],
      ],
    },
  ],
};
const base = { stat: null, unit: null, exact: true };
const mean: Match = { ...base, quantity: "T", stat: "mean", value: 2.026, decimals: 3, unit: "s", computed: 2.02567, anchor: { id: "p-1" } };
const close: Match = { ...base, quantity: "c", value: 818, decimals: 0, computed: 820.83, exact: false, anchor: { id: "p-1" } };
const ice: Match[] = [
  { ...base, quantity: "Mass of ice, Trial 1", value: 38.9, decimals: 1, unit: "g", computed: 38.9, anchor: { id: "t-1:r1:c0" } },
  { ...base, quantity: "Mass of ice, Trial 2", value: 41.2, decimals: 1, unit: "g", computed: 41.2, anchor: { id: "t-1:r2:c0" } },
];

afterEach(cleanup);
const row = (name: RegExp) => screen.getByRole("row", { name }).textContent;

describe("MatchList", () => {
  it("shows each result as the report states it and as it was recomputed", () => {
    render(<MatchList document={doc} matches={[mean]} flagged={false} onShow={() => {}} />);
    expect(row(/^T/)).toBe("T (mean)2.026 s2.02567");
    expect(screen.getByRole("columnheader", { name: "Recomputed" })).toBeTruthy();
    // Nothing is only close here, so the sign for it is not explained.
    expect(screen.queryByText(/rounding/)).toBeNull();
  });

  it("marks a result that only rounding on the way explains", () => {
    render(<MatchList document={doc} matches={[close]} flagged={false} onShow={() => {}} />);
    expect(row(/^c/)).toBe("c818≈ 820.83");
    expect(screen.getByText(/≈ .*rounding/)).toBeTruthy();
  });

  it("keeps the cells of one column in one row until it is opened", () => {
    render(<MatchList document={doc} matches={[mean, ...ice]} flagged={false} onShow={() => {}} />);
    expect(screen.queryByRole("row", { name: /Trial 1/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Mass of ice 2 cells", expanded: false }));
    expect(row(/Trial 1/)).toBe("Trial 138.9 g38.9");
    expect(row(/Trial 2/)).toBe("Trial 241.2 g41.2");
  });

  it("leads from a result to its place in the report", () => {
    const onShow = vi.fn();
    render(<MatchList document={doc} matches={[mean, ...ice]} flagged={false} onShow={onShow} />);
    fireEvent.click(screen.getByRole("button", { name: "T (mean)" }));
    expect(onShow).toHaveBeenLastCalledWith("p-1");
    fireEvent.click(screen.getByRole("button", { name: /Mass of ice/ }));
    fireEvent.click(within(screen.getByRole("row", { name: /Trial 2/ })).getByRole("button"));
    expect(onShow).toHaveBeenLastCalledWith("t-1:r2:c0");
  });

  it("is open when it is all there is to show, and closed under a list of flags", () => {
    render(<MatchList document={doc} matches={[mean]} flagged={false} onShow={() => {}} />);
    expect(document.querySelector("details")?.open).toBe(true);
    expect(screen.getByText("1 result matches")).toBeTruthy();
    cleanup();
    render(<MatchList document={doc} matches={[mean, close]} flagged onShow={() => {}} />);
    expect(screen.getByText("2 other results match")).toBeTruthy();
    expect(document.querySelector("details")?.open).toBe(false);
  });
});

describe("UncheckedList", () => {
  const items = [
    { text: "slope = 4.01E-15 eV s", anchorId: "p-9" },
    { text: "Our results agree with Boyle's law.", anchorId: null },
  ];

  it("leads from a result to its place in the report, where that is known", () => {
    const onShow = vi.fn();
    render(<UncheckedList items={items} flagged={false} onShow={onShow} />);
    expect(screen.getByText("2 results not checked")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "slope = 4.01E-15 eV s" }));
    expect(onShow).toHaveBeenCalledWith("p-9");
    expect(screen.getByText("Our results agree with Boyle's law.").closest("button")).toBeNull();
  });

  it("is open when there are no flags, and closed under a list of them", () => {
    render(<UncheckedList items={items} flagged={false} onShow={() => {}} />);
    expect(document.querySelector("details")?.open).toBe(true);
    cleanup();
    render(<UncheckedList items={items.slice(0, 1)} flagged onShow={() => {}} />);
    expect(screen.getByText("1 result not checked")).toBeTruthy();
    expect(document.querySelector("details")?.open).toBe(false);
  });
});
