import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { allFlags, ohm } from "@/features/landing/data";
import { FlagList } from "./flag-list";
import { traceToText } from "./format";

function Harness({ onShow = () => {} }: { onShow?: (id: string) => void }) {
  const [selected, setSelected] = useState<string | null>(null);
  return (
    <FlagList
      flags={allFlags}
      selectedId={selected}
      onSelect={(id) => setSelected((cur) => (cur === id ? null : id))}
      onShowInReport={(f) => onShow(f.anchor.id)}
    />
  );
}

beforeEach(() => {
  Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
});
afterEach(cleanup);

const card = (check: string) => screen.getByRole("article", { name: new RegExp(`^${check}`) });

describe("FlagList", () => {
  it("names the severity in text, not only in color", () => {
    render(<Harness />);
    expect(within(card("H-02")).getByText("Info")).toBeTruthy();
    expect(within(card("B-01")).getByText("Error")).toBeTruthy();
  });

  it("shows reported and expected values", () => {
    render(<Harness />);
    const b01 = card("B-01");
    expect(within(b01).getByText("9.35 ± 0.03 m/s²")).toBeTruthy();
    expect(within(b01).getByText("9.35 ± 0.05 m/s²")).toBeTruthy();
  });

  it("shows a conclusion next to the reference that it talks about", () => {
    render(<Harness />);
    expect(within(card("G-01")).getByText("Reference")).toBeTruthy();
    expect(within(card("G-01")).getByText("9.81 m/s²")).toBeTruthy();
    expect(within(card("G-01")).queryByText("Expected")).toBeNull();
  });

  it("shows a dash where the engine gives no expected value, as for an impossible mean", () => {
    // H-03 as the API sends it: the mean that was written, and no single mean to expect in its place.
    const h03 = {
      ...allFlags[0],
      id: "h03",
      check: "H-03",
      quantity: "I",
      reported: { value: 0.025, uncertainty: null, unit: "A" },
      expected: { value: null, uncertainty: null, unit: "A" },
    };
    render(<FlagList flags={[h03]} selectedId={null} onSelect={() => {}} onShowInReport={() => {}} />);
    expect(within(card("H-03")).getByText("0.025 A")).toBeTruthy();
    expect(within(card("H-03")).getByText("–")).toBeTruthy();
  });

  it("names the likely mistake on the card before it is opened", async () => {
    render(<Harness />);
    expect(within(card("B-01")).getByText("Power factor dropped")).toBeTruthy();
    // Once open, the detail names it with its confidence, and it is not said twice.
    fireEvent.click(within(card("B-01")).getByRole("button", { expanded: false }));
    await within(card("B-01")).findByRole("region", { name: "Error fingerprint" });
    expect(within(card("B-01")).getAllByText("Power factor dropped")).toHaveLength(1);
  });

  it("does not present a mistake that is only possible as the cause", () => {
    const possible = { ...allFlags[0], fingerprint: { code: "M-03", confidence: "possible" as const } };
    render(<FlagList flags={[possible]} selectedId={null} onSelect={() => {}} onShowInReport={() => {}} />);
    expect(screen.getByText("Possibly: SD and SE swapped")).toBeTruthy();
  });

  it("filters by severity", async () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole("button", { name: /Error/, pressed: true }));
    await waitFor(() => expect(screen.queryByRole("article", { name: /^B-01/ })).toBeNull());
    expect(card("H-02")).toBeTruthy();
  });

  it("copies the trace as text", async () => {
    render(<Harness />);
    fireEvent.click(within(card("B-01")).getByRole("button", { name: "Copy trace" }));
    const b01 = allFlags.find((f) => f.check === "B-01")!;
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledWith(traceToText(b01)));
    expect(await within(card("B-01")).findByRole("button", { name: "Copied" })).toBeTruthy();
  });

  it("says so for a moment when the browser refuses to copy the trace", async () => {
    vi.mocked(navigator.clipboard.writeText).mockRejectedValueOnce(new DOMException("Write permission denied.", "NotAllowedError"));
    render(<Harness />);
    const b01 = card("B-01");
    fireEvent.click(within(b01).getByRole("button", { name: "Copy trace" }));
    expect(await within(b01).findByRole("button", { name: "Copy failed" })).toBeTruthy();
    expect(within(b01).getByText("Copy failed", { selector: "[aria-live]" })).toBeTruthy();
    // Then the button is back for another try.
    expect(await within(b01).findByRole("button", { name: "Copy trace" }, { timeout: 3000 })).toBeTruthy();
  });

  it("Explain opens the detail with fingerprint, explanation and trace", async () => {
    render(<Harness />);
    fireEvent.click(within(card("B-01")).getByRole("button", { name: "Explain" }));
    const b01 = card("B-01");
    expect(await within(b01).findByText(/power factor 2 on T is dropped/)).toBeTruthy();
    expect(within(b01).getByText("Power factor dropped")).toBeTruthy();
    expect(within(b01).getByRole("region", { name: "Calculation trace" })).toBeTruthy();
  });

  it("says so when no known mistake reproduces the number", async () => {
    const unknown = { ...allFlags[0], fingerprint: { code: null, confidence: "unclassified" as const } };
    render(<FlagList flags={[unknown]} selectedId={unknown.id} onSelect={() => {}} onShowInReport={() => {}} />);
    expect(await screen.findByText("No known mistake reproduces this number.")).toBeTruthy();
    expect(screen.queryByText("Unknown")).toBeNull();
    expect(traceToText(unknown)).not.toContain("Fingerprint");
  });

  it("does not speak of a mistake behind a number where the engine looked for none", async () => {
    const g01 = allFlags.find((f) => f.check === "G-01")!;
    render(<FlagList flags={[g01]} selectedId={g01.id} onSelect={() => {}} onShowInReport={() => {}} />);
    expect(await screen.findByRole("region", { name: "Calculation trace" })).toBeTruthy();
    expect(screen.queryByText("No known mistake reproduces this number.")).toBeNull();
    expect(screen.queryByRole("region", { name: "Error fingerprint" })).toBeNull();
  });

  it("Show in report hands over the anchor", () => {
    const onShow = vi.fn();
    render(<Harness onShow={onShow} />);
    fireEvent.click(within(card("B-01")).getByRole("button", { name: "Show in report" }));
    expect(onShow).toHaveBeenCalledWith("p-13");
  });

  it("opens a chart of the agreement check against the reference", async () => {
    render(<Harness />);
    fireEvent.click(within(card("G-01")).getByRole("button", { expanded: false }));
    expect(await within(card("G-01")).findByRole("img", { name: /against g_ref = 9\.81/ })).toBeTruthy();
  });

  it("charts a regression flag from the claim graph it is given", async () => {
    const f01 = allFlags.find((f) => f.check === "F-01")!;
    render(<FlagList flags={[f01]} graph={ohm.graph} selectedId={f01.id} onSelect={() => {}} onShowInReport={() => {}} />);
    expect(await within(card("F-01")).findByRole("img", { name: /^V against I: 7 data points/ })).toBeTruthy();
  });
});
