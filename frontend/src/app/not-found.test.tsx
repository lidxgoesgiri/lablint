import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import NotFound from "./not-found";

afterEach(cleanup);

it("says the page is missing and leads back into the app", () => {
  render(<NotFound />);

  expect(screen.getByRole("heading", { level: 1, name: "Page not found" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Check a report" }).getAttribute("href")).toBe("/check");
  expect(screen.getByRole("link", { name: "Back to the start" }).getAttribute("href")).toBe("/");
});
