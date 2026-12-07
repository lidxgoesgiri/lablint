import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import RunError from "./error";

afterEach(cleanup);

it("says the page broke, offers another try and a way back to the upload", () => {
  const retry = vi.fn();
  render(<RunError error={new Error("boom")} retry={retry} />);

  expect(screen.getByRole("heading", { level: 1, name: "This page could not be shown" })).toBeTruthy();
  // The reason is for the console, not for a student.
  expect(screen.queryByText(/boom/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalledOnce();
  expect(screen.getByRole("link", { name: "Check a report" }).getAttribute("href")).toBe("/check");
});
