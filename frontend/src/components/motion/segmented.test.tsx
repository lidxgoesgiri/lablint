import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Segmented } from "./segmented";

const OPTIONS = [
  { value: "a", label: "Alpha" },
  { value: "b", label: "Beta" },
  { value: "c", label: "Gamma" },
] as const;

type Value = (typeof OPTIONS)[number]["value"];

function Harness({ variant, initial = null }: { variant: "tabs" | "buttons"; initial?: Value | null }) {
  const [value, setValue] = useState<Value | null>(initial);
  return <Segmented variant={variant} options={[...OPTIONS]} value={value} onChange={setValue} label="Pick one" />;
}

beforeAll(() => {
  window.matchMedia = vi.fn().mockReturnValue({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }) as never;
});
afterEach(cleanup);

describe("Segmented", () => {
  it("as buttons: nothing is pressed until one is chosen, and the clipped copy stays out of the accessibility tree", () => {
    render(<Harness variant="buttons" />);
    expect(screen.getAllByRole("button").map((b) => b.getAttribute("aria-pressed"))).toEqual(["false", "false", "false"]);
    fireEvent.click(screen.getByRole("button", { name: "Beta" }));
    expect(screen.getByRole("button", { name: "Beta", pressed: true })).toBeTruthy();
    // Each label is rendered twice (base row and active-colored copy) but exposed once.
    expect(screen.getAllByText("Beta")).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "Beta" })).toHaveLength(1);
  });

  it("as tabs: only the selected tab is in the tab order and arrow keys move the selection", () => {
    render(<Harness variant="tabs" initial="a" />);
    const tab = (name: string) => screen.getByRole("tab", { name });
    expect(tab("Alpha").getAttribute("aria-selected")).toBe("true");
    expect([tab("Alpha").tabIndex, tab("Beta").tabIndex]).toEqual([0, -1]);

    fireEvent.keyDown(tab("Alpha"), { key: "ArrowRight" });
    expect(tab("Beta").getAttribute("aria-selected")).toBe("true");
    expect(document.activeElement).toBe(tab("Beta"));

    fireEvent.keyDown(tab("Beta"), { key: "ArrowLeft" });
    fireEvent.keyDown(tab("Alpha"), { key: "ArrowLeft" });
    expect(tab("Gamma").getAttribute("aria-selected")).toBe("true");
  });
});
