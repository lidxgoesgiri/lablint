import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { bandul, ohm } from "@/features/landing/data";
import type { Claim, ClaimGraph } from "@/lib/api/types";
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
    fireEvent.click(item(/^g \(value\) = 9\.35 ± 0\.03 m\/s²/));
    const anchor = screen.getByRole("button", { name: /^Claim g \(value\).*Result: g = 9\.35/ });
    expect(anchor.getAttribute("aria-pressed")).toBe("true");
  });

  it("selecting a highlight selects its item", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: /^Formula g = 4\*pi\^2\*L\/T\^2/ }));
    expect(screen.getByRole("button", { name: /^g = 4\*pi\^2\*L\/T\^2/, pressed: true })).toBeTruthy();
  });

  it("edits, deletes and adds items before confirming", () => {
    const onConfirm = setup();

    fireEvent.click(screen.getByRole("button", { name: "Edit g (value) = 9.35 ± 0.03 m/s²" }));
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

  it("cancelling a new item removes that item, not the claim an undo moved into its place", () => {
    const onConfirm = setup();
    fireEvent.click(screen.getByRole("button", { name: /^Delete T \(mean\)/ }));
    // The blank claim is the last row. The undo puts T (mean) back on top, so every claim below moves down one.
    fireEvent.click(screen.getByRole("button", { name: "Add item" }));
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    fireEvent.click(within(screen.getByRole("form", { name: "Edit item" })).getByRole("button", { name: "Cancel" }));
    fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
    expect(onConfirm.mock.calls[0][0]).toEqual(bandul.graph);
  });

  it("keeps the selection on its item when an undo moves the rows", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: /^Delete T \(mean\)/ }));
    fireEvent.click(item(/^g \(value\)/));
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.getByRole("button", { name: /^g \(value\)/, pressed: true })).toBeTruthy();
  });

  it("drops a new item that was never saved when another row is opened instead", async () => {
    const onConfirm = setup();
    fireEvent.click(screen.getByRole("button", { name: "Add item" }));
    fireEvent.click(screen.getByRole("button", { name: "Edit g (value) = 9.35 ± 0.03 m/s²" }));
    // One editor is left once the blank row has faded out: the one of g.
    const form = await screen.findByRole("form", { name: "Edit item" });
    fireEvent.click(within(form).getByRole("button", { name: "Cancel" }));
    fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
    // Left in the list, the blank claim would be sent and the API would refuse the whole save.
    expect(onConfirm.mock.calls[0][0]).toEqual(bandul.graph);
  });

  it("says where a calculated quantity without a value comes from, not that it is unknown", () => {
    const g = { name: "g", kind: "derived" as const, unit: "m/s^2", value: null, anchor_id: "p-1", source_text: "g" };
    const graph = { version: 1 as const, quantities: [g, { ...g, name: "k", unit: null }], formulas: [], claims: [], statements: [] };
    render(<ConfirmScreen document={bandul.document} graph={graph} onConfirm={() => {}} />);
    expect(item(/^g: calculated, in m\/s²/)).toBeTruthy();
    expect(item(/^k: calculated/)).toBeTruthy();
    expect(screen.queryByText(/\?/, { selector: "li *" })).toBeNull();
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
    fireEvent.click(screen.getByRole("button", { name: "Edit g (value) = 9.35 ± 0.03 m/s²" }));
    const form = screen.getByRole("form", { name: "Edit item" });
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "nine" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    expect(within(form).getByText("Enter a number")).toBeTruthy();
  });

  it("shows a save error inside the sticky confirm bar next to the confirm button", () => {
    render(
      <ConfirmScreen
        document={bandul.document}
        graph={bandul.graph}
        onConfirm={vi.fn()}
        error="Formula for g could not be read."
      />,
    );
    const confirm = screen.getByRole("button", { name: "Looks right, check the numbers" });
    const alert = screen.getByRole("alert");
    expect(alert.textContent).toBe("Formula for g could not be read.");
    expect(confirm.parentElement?.contains(alert)).toBe(true);
  });
});

const g = bandul.graph.claims.find((c) => c.quantity === "g" && c.stat === "value")!;

/** Opens the editor of a lone claim. `saved` saves it and returns what confirming would send to the check. */
function claimEditor(claim: Claim) {
  const onConfirm = vi.fn();
  const graph = { version: 1 as const, quantities: [], formulas: [], claims: [claim], statements: [] };
  render(<ConfirmScreen document={bandul.document} graph={graph} onConfirm={onConfirm} />);
  fireEvent.click(screen.getByRole("button", { name: /^Edit / }));
  const form = within(screen.getByRole("form", { name: "Edit item" }));
  const saved = () => {
    fireEvent.click(form.getByRole("button", { name: "Save" }));
    fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
    return onConfirm.mock.calls[0][0].claims[0] as Claim;
  };
  return { field: (label: string) => form.getByLabelText<HTMLInputElement>(label), saved };
}

// The engine's rounding checks read `decimals`: how many digits the report wrote after the separator.
describe("ConfirmScreen claim decimals", () => {
  it("shows a value as the report writes it and keeps its decimals when another field changes", () => {
    const { field, saved } = claimEditor({ ...g, value: 9.3, decimals: 2 });
    expect(field("Value").value).toBe("9.30");
    fireEvent.change(field("Uncertainty (optional)"), { target: { value: "0,05" } });
    expect(saved()).toMatchObject({ value: 9.3, decimals: 2, uncertainty: 0.05 });
  });

  it("takes the decimals from a value that is retyped", () => {
    const { field, saved } = claimEditor({ ...g, value: 9.3, decimals: 2 });
    fireEvent.change(field("Value"), { target: { value: "9,3" } });
    expect(saved()).toMatchObject({ value: 9.3, decimals: 1 });
  });

  it("leaves value and decimals alone when the decimals cannot print the value", () => {
    // "6 × 10^-3 A" has no digit after the separator: printed with none, 0.006 would read 0.
    const { field, saved } = claimEditor({ ...g, value: 0.006, decimals: 0, uncertainty: null, unit: "A" });
    expect(field("Value").value).toBe("0.006");
    fireEvent.change(field("Quantity"), { target: { value: "I" } });
    expect(saved()).toMatchObject({ quantity: "I", value: 0.006, decimals: 0 });
  });
});

describe("ConfirmScreen anchors", () => {
  const foundIn = () => screen.getByLabelText<HTMLSelectElement>("Found in");

  it("offers the cells of a table as the place an item was found", () => {
    const { saved } = claimEditor({ ...g, anchor_id: "t-1:r1:c1", source_text: "1.82" });
    expect(foundIn().value).toBe("t-1:r1:c1");
    expect(foundIn().selectedOptions[0].textContent).toBe("Table · T (s) — 1.82");
    fireEvent.change(foundIn(), { target: { value: "t-1:r2:c1" } });
    expect(saved()).toMatchObject({ anchor_id: "t-1:r2:c1", source_text: "1.84" });
  });

  it("keeps a place the report has no element for, instead of showing another one", () => {
    const { saved } = claimEditor({ ...g, anchor_id: "d1:t1:r4:c2", source_text: "9.35" });
    expect(foundIn().value).toBe("d1:t1:r4:c2");
    expect(saved()).toMatchObject({ anchor_id: "d1:t1:r4:c2", source_text: "9.35" });
  });
});

// A fit is recomputed from the two data columns it names, and only when it names both (contracts 2, F-01).
describe("ConfirmScreen regression axes", () => {
  /** Opens the editor of R (slope) in the Ohm's law report. `sent` saves it and returns the claim confirming sends. */
  const slope = (graph: ClaimGraph = ohm.graph) => {
    const onConfirm = vi.fn();
    render(<ConfirmScreen document={ohm.document} graph={graph} onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole("button", { name: /^Edit R \(slope\)/ }));
    const form = within(screen.getByRole("form", { name: "Edit item" }));
    const sent = () => {
      fireEvent.click(form.getByRole("button", { name: "Save" }));
      fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
      return (onConfirm.mock.calls[0][0] as ClaimGraph).claims[0];
    };
    return { form, sent };
  };

  it("picks the columns of a fit from the data columns", () => {
    const { form, sent } = slope();
    const x = form.getByLabelText<HTMLSelectElement>("x column (optional)");
    expect(x.value).toBe("I");
    expect([...x.options].map((o) => o.textContent)).toEqual(["Not set", "I", "V"]);
    fireEvent.change(x, { target: { value: "V" } });
    fireEvent.change(form.getByLabelText("y column (optional)"), { target: { value: "I" } });
    expect(sent()).toMatchObject({ stat: "slope", x: "V", y: "I" });
  });

  it("drops the columns of a claim that is no fit any more", () => {
    const { form, sent } = slope();
    fireEvent.change(form.getByLabelText("Statistic"), { target: { value: "value" } });
    expect(form.queryByLabelText(/column/)).toBeNull();
    expect(sent()).toMatchObject({ stat: "value", x: null, y: null });
  });

  it("takes the columns as typed names when the graph has no data columns", () => {
    const { form, sent } = slope({ ...ohm.graph, quantities: [] });
    const x = form.getByLabelText<HTMLInputElement>("x column (optional)");
    expect(x.tagName).toBe("INPUT");
    expect(x.value).toBe("I");
    fireEvent.change(x, { target: { value: "I mA" } });
    fireEvent.click(form.getByRole("button", { name: "Save" }));
    expect(form.getByText(/letters, digits and _ only/)).toBeTruthy();
    fireEvent.change(x, { target: { value: "I_mA" } });
    expect(sent()).toMatchObject({ x: "I_mA", y: "V" });
  });
});

// A save the API refuses comes back as "The request is not valid" with no word on which item, so
// the editor holds the API's rules for a claim graph itself (backend engine/graph.py).
describe("ConfirmScreen editor rules", () => {
  /** Adds an item of one kind and hands over its open editor. `sent` is what confirming would send. */
  const added = (kind: string) => {
    const onConfirm = setup();
    fireEvent.change(screen.getByLabelText("Missing something?"), { target: { value: kind } });
    fireEvent.click(screen.getByRole("button", { name: "Add item" }));
    const form = within(screen.getByRole("form", { name: "Edit item" }));
    return {
      form,
      type: (label: string, value: string) => fireEvent.change(form.getByLabelText(label), { target: { value } }),
      save: () => fireEvent.click(form.getByRole("button", { name: "Save" })),
      sent: () => {
        fireEvent.click(screen.getByRole("button", { name: "Looks right, check the numbers" }));
        return onConfirm.mock.calls[0][0] as ClaimGraph;
      },
    };
  };

  it("refuses a name that is more than letters, digits and _", () => {
    const { form, type, save, sent } = added("claims");
    type("Quantity", "g ref");
    type("Value", "9,81");
    save();
    expect(form.getByText(/letters, digits and _ only/)).toBeTruthy();
    type("Quantity", "g_ref");
    save();
    expect(sent().claims.at(-1)).toMatchObject({ quantity: "g_ref", value: 9.81, decimals: 2 });
  });

  it("refuses a formula written with signs the engine cannot read", () => {
    const { form, type, save, sent } = added("formulas");
    type("Target", "g");
    // Read by nobody, such a formula is skipped and its claim goes unchecked without a word.
    for (const unreadable of ["4·π²·L/T²", "0,5*m*v^2"]) {
      type("Expression", unreadable);
      save();
      expect(form.getByText(/a decimal point, as in 4\*pi\^2\*L\/T\^2/)).toBeTruthy();
    }
    type("Expression", "4*pi^2*L/T^2");
    save();
    expect(sent().formulas.at(-1)).toMatchObject({ target: "g", expr: "4*pi^2*L/T^2" });
  });

  it("asks a constant for its value and a data column for its values", () => {
    const { form, type, save, sent } = added("quantities");
    type("Name", "g_ref");
    save();
    // The label does not call this value optional: a constant has one.
    expect(form.getByLabelText("Value").getAttribute("aria-invalid")).toBe("true");
    type("Kind", "data_column");
    save();
    expect(form.getByLabelText("Value (optional)").getAttribute("aria-invalid")).toBeNull();
    expect(form.getByLabelText("Values").getAttribute("aria-invalid")).toBe("true");
    type("Values", "2,03; 2,05");
    save();
    expect(sent().quantities.at(-1)).toMatchObject({ name: "g_ref", kind: "data_column", value: null, values: [2.03, 2.05] });
  });

  it("refuses a negative uncertainty", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "Edit g (value) = 9.35 ± 0.03 m/s²" }));
    const form = within(screen.getByRole("form", { name: "Edit item" }));
    fireEvent.change(form.getByLabelText("Uncertainty (optional)"), { target: { value: "-0,03" } });
    fireEvent.click(form.getByRole("button", { name: "Save" }));
    expect(form.getByText("Cannot be negative")).toBeTruthy();
  });

  it("lets a statement that only gives a percent error go without a reference", () => {
    const { type, save, sent } = added("statements");
    type("Kind", "percent_error_only");
    type("Quantity", "g");
    save();
    // The row names what there is, with no "null" where the reference would be.
    expect(screen.getByRole("button", { name: /^g percent error only/, pressed: true }).textContent).not.toContain("null");
    expect(sent().statements.at(-1)).toMatchObject({ kind: "percent_error_only", quantity: "g", reference: null });
  });
});
