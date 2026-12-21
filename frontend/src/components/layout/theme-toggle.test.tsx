import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { THEME_INIT_SCRIPT, THEME_STORAGE_KEY } from "@/lib/theme-script";
import { ThemeToggle } from "./theme-toggle";

const root = document.documentElement;

beforeEach(() => {
  localStorage.clear();
  root.className = "";
  root.removeAttribute("data-theme-pref");
  // An OS that prefers the light theme.
  window.matchMedia = vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })) as never;
  new Function(THEME_INIT_SCRIPT)();
});
afterEach(cleanup);

async function open() {
  fireEvent.click(screen.getByRole("button", { name: "Color theme" }));
  return screen.findAllByRole("menuitemradio");
}

describe("ThemeToggle", () => {
  it("is one button with the icon of every choice in its markup, for CSS to pick from", () => {
    render(<ThemeToggle />);
    const icons = screen.getByRole("button", { name: "Color theme" }).querySelectorAll("[data-theme-icon]");
    expect([...icons].map((icon) => icon.getAttribute("data-theme-icon"))).toEqual(["system", "light", "dark"]);
  });

  it("offers System, Light and Dark, with the current choice checked and what System comes to", async () => {
    render(<ThemeToggle />);
    const items = await open();
    expect(items.map((item) => item.textContent)).toEqual(["System (light)", "Light", "Dark"]);
    expect(items.map((item) => item.getAttribute("aria-checked"))).toEqual(["true", "false", "false"]);
  });

  it("switches the page to the choice, stores it and says so", async () => {
    render(<ThemeToggle />);
    const [, , dark] = await open();
    await act(async () => fireEvent.click(dark));

    expect(root.classList.contains("dark")).toBe(true);
    expect(root.dataset.themePref).toBe("dark");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(screen.getByText("Dark theme").getAttribute("aria-live")).toBe("polite");
  });
});
