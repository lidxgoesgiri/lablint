import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import { Personas } from "./personas";

beforeAll(() => {
  // Reduced motion: the section renders at rest and loads no scroll library.
  window.matchMedia = vi.fn().mockReturnValue({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }) as never;
});
afterEach(cleanup);

const dashboard = () => within(screen.getByRole("tabpanel")).queryByRole("link", { name: /class dashboard/i });

it("leads the teaching assistant, who grades a whole class, to the class dashboard", async () => {
  render(<Personas />);

  // A student checks one report: nothing about a class there.
  expect(dashboard()).toBeNull();
  fireEvent.click(screen.getByRole("tab", { name: "Teaching assistant" }));
  // The student's panel leaves first; this one is in once its title shows.
  await screen.findByRole("heading", { name: "Stop recomputing by hand" });
  expect(dashboard()?.getAttribute("href")).toBe("/batches/demo");
});
