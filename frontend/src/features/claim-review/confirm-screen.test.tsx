import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { bandul } from "@/features/landing/data";
import { ConfirmScreen } from "./confirm-screen";

beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
  window.matchMedia = vi.fn().mockReturnValue({ matches: true }) as never;
});
afterEach(cleanup);

const setup = () => {
  const onConfirm = vi.fn();
  render(<ConfirmScreen document={bandul.document} graph={bandul.graph} onConfirm={onConfirm} />);
  return onConfirm;
};

const item = (text: RegExp) => screen.getByRole("button", { name: text, pressed: false });

describe("ConfirmScreen", () => {
  it("selecting an item highlights its anchor in the report", () => {
    setup();
    fireEvent.click(item(/^g \(value\) = 9\.35 ± 0\.03 m\/s\^2/));
    const anchor = screen.getByRole("button", { name: /^Claim g \(value\).*Hasil: g = 9,35/ });
    expect(anchor.getAttribute("aria-pressed")).toBe("true");
  });

  it("selecting a highlight selects its item", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: /^Formula g = 4\*pi\^2\*L\/T\^2/ }));
    expect(screen.getByRole("button", { name: /^g = 4\*pi\^2\*L\/T\^2/, pressed: true })).toBeTruthy();
  });

  it("edits, deletes and adds items before confirming", () => {
    const onConfirm = setup();

    fireEvent.click(screen.getByRole("button", { name: "Edit g (value) = 9.35 ± 0.03 m/s^2" }));
    const form = screen.getByRole("form", { name: "Edit item" });
    fireEvent.change(within(form).getByLabelText("Uncertainty (optional)"), { target: { value: "0,05" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    fireEvent.click(screen.getByRole("button", { name: /^Delete h \(value\)/ }));

    fireEvent.change(screen.getByLabelText("Missing something?"), { target: { value: "formulas" } });
    fireEvent.click(screen.getByRole("button", { name: "Add item" }));
    const added = screen.getByRole("form", { name: "Edit item" });
    fireEvent.change(within(added).getByLabelText("Target"), { target: { value: "T_mean" } });
    fireEvent.change(within(added).getByLabelText("Expression"), { target: { value: "T" } });
    fireEvent.click(within(added).getByRole("button", { name: "Save" }));

    fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
    const graph = onConfirm.mock.calls[0][0];
    expect(graph.claims.find((c: { quantity: string }) => c.quantity === "g").uncertainty).toBe(0.05);
    expect(graph.claims.some((c: { quantity: string }) => c.quantity === "h")).toBe(false);
    expect(graph.formulas.at(-1)).toMatchObject({ target: "T_mean", expr: "T" });
  });

  it("brings a deleted item back in its place with Undo", async () => {
    const onConfirm = setup();
    const row = () => screen.queryByRole("button", { name: /^T \(sd\) = 0\.0097 s/ });
    fireEvent.click(screen.getByRole("button", { name: /^Delete T \(sd\)/ }));
    // The row leaves with an exit animation, so it is gone a moment later.
    await waitFor(() => expect(row()).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(row()).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
    expect(onConfirm.mock.calls[0][0]).toEqual(bandul.graph);
  });

  it("does not offer to check a report with no items", () => {
    const onConfirm = vi.fn();
    const nothing = { version: 1 as const, quantities: [], formulas: [], claims: [], statements: [] };
    render(<ConfirmScreen document={bandul.document} graph={nothing} onConfirm={onConfirm} />);

    const confirm = screen.getByRole("button", { name: "Looks right, check the numbers" });
    fireEvent.click(confirm);
    expect(onConfirm).not.toHaveBeenCalled();
    expect((confirm as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText("Add at least one item to check")).toBeTruthy();
  });

  it("lists what was left out of the check, with the text it came from and why", () => {
    render(
      <ConfirmScreen
        document={bandul.document}
        graph={{ version: 1, quantities: [], formulas: [], claims: [], statements: [] }}
        rejected={[
          {
            kind: "quantity",
            reason: "ambiguous_number",
            detail: "L 1.2 can be read two ways",
            item: { name: "L", anchor_id: "p-6", source_text: "L = 1.200 ± 0.005 m" },
          },
          {
            kind: "formula",
            reason: "formula",
            detail: "undefined: L, T",
            item: { target: "g", expr: "4*pi^2*L/T^2", anchor_id: "p-11", source_text: "g = 4·pi²·L / T²" },
          },
        ]}
        onConfirm={vi.fn()}
      />,
    );

    const leftOut = screen.getByRole("region", { name: "2 items left out of the check" });
    expect(within(leftOut).getByText("L = 1.200 ± 0.005 m")).toBeTruthy();
    expect(within(leftOut).getByText(/can be read two ways, for example 1\.200 as 1\.2 or as 1200/)).toBeTruthy();
    // What the API said about it stays visible: it names what is undefined.
    expect(within(leftOut).getByText("undefined: L, T")).toBeTruthy();
    expect(within(leftOut).getByText(/will not check them/)).toBeTruthy();
  });

  it("lists a column that was kept without its uncertainty apart from what was left out", () => {
    render(
      <ConfirmScreen
        document={bandul.document}
        graph={bandul.graph}
        rejected={[
          {
            // The API kept T in the graph and dropped only the number it could not find.
            kind: "quantity",
            reason: "number",
            detail: "uncertainty 0.006 is not written at the anchor; T is kept without it",
            item: { name: "T", kind: "data_column", uncertainty: 0.006, anchor_id: "t-1", source_text: "T (s)" },
          },
          {
            kind: "claim",
            reason: "ambiguous_number",
            detail: "T mean 2.2 can be read two ways",
            item: { quantity: "T", stat: "mean", anchor_id: "p-9", source_text: "T = 2.200 s" },
          },
        ]}
        onConfirm={vi.fn()}
      />,
    );

    const kept = screen.getByRole("region", { name: "1 item kept without a number" });
    expect(within(kept).getByText("T (s)")).toBeTruthy();
    expect(within(kept).getByText(/T is kept without it/)).toBeTruthy();
    // The claim really is out of the check, and the column is not counted with it.
    const leftOut = screen.getByRole("region", { name: "1 item left out of the check" });
    expect(within(leftOut).getByText("T = 2.200 s")).toBeTruthy();
    expect(within(leftOut).queryByText("T (s)")).toBeNull();
  });

  it("rejects a value that is not a number", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "Edit g (value) = 9.35 ± 0.03 m/s^2" }));
    const form = screen.getByRole("form", { name: "Edit item" });
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "nine" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    expect(within(form).getByText("Enter a number")).toBeTruthy();
  });
});
