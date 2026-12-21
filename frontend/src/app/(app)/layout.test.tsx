import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import AppLayout from "./layout";

afterEach(cleanup);

it("leads from every app page to the upload form and to the class dashboard", () => {
  render(<AppLayout params={Promise.resolve({})}>page</AppLayout>);
  const nav = within(screen.getByRole("navigation", { name: "App" }));

  expect(nav.getByRole("link", { name: "Check a report" }).getAttribute("href")).toBe("/check");
  expect(nav.getByRole("link", { name: "Class dashboard" }).getAttribute("href")).toBe("/batches/demo");
});

it("has the theme menu on every app page", () => {
  render(<AppLayout params={Promise.resolve({})}>page</AppLayout>);
  const nav = within(screen.getByRole("navigation", { name: "App" }));
  expect(nav.getByRole("button", { name: "Color theme" }).getAttribute("aria-haspopup")).toBe("menu");
});
