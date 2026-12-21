import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useTheme } from "./theme";
import { THEME_INIT_SCRIPT, THEME_STORAGE_KEY } from "./theme-script";

const root = document.documentElement;

/** An OS that prefers dark or light, and can change its mind while the page is open. */
function os(dark: boolean, { listeners = true } = {}) {
  let changed: (() => void) | undefined;
  const query = {
    get matches() {
      return dark;
    },
    addEventListener: listeners ? (_type: string, listener: () => void) => (changed = listener) : undefined,
    removeEventListener: listeners ? vi.fn() : undefined,
  };
  window.matchMedia = vi.fn(() => query) as never;
  return {
    switchTo(next: "dark" | "light") {
      dark = next === "dark";
      changed?.();
    },
  };
}

/** What the inline script in <head> does before the first paint. */
function runInitScript() {
  new Function(THEME_INIT_SCRIPT)();
}

beforeEach(() => {
  localStorage.clear();
  root.className = "";
  root.removeAttribute("data-theme-pref");
  root.removeAttribute("style");
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  document.head.innerHTML = "";
});

describe("the script in <head>", () => {
  it("follows the OS when nothing is stored", () => {
    os(true);
    runInitScript();
    expect(root.dataset.themePref).toBe("system");
    expect(root.classList.contains("dark")).toBe(true);
    expect(root.style.colorScheme).toBe("dark");
  });

  it("keeps a stored choice, whatever the OS prefers", () => {
    os(true);
    localStorage.setItem(THEME_STORAGE_KEY, "light");
    runInitScript();
    expect(root.dataset.themePref).toBe("light");
    expect(root.classList.contains("dark")).toBe(false);
    expect(root.style.colorScheme).toBe("light");
  });

  it("falls back to the OS for a value it does not know, or storage it may not read", () => {
    os(false);
    localStorage.setItem(THEME_STORAGE_KEY, "sepia");
    runInitScript();
    expect(root.dataset.themePref).toBe("system");
    expect(root.classList.contains("dark")).toBe(false);

    os(true);
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    runInitScript();
    expect(root.dataset.themePref).toBe("system");
    expect(root.classList.contains("dark")).toBe(true);
  });

  it("gives the browser chrome the background of the theme it picked", () => {
    os(false);
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    document.head.innerHTML =
      '<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0c0b0a"><meta name="theme-color" media="(prefers-color-scheme: light)" content="#faf8f5">';
    runInitScript();
    const colors = [...document.querySelectorAll("meta[name=theme-color]")].map((meta) => meta.getAttribute("content"));
    expect(colors).toEqual(["#0c0b0a", "#0c0b0a"]);
  });

  it("is a plain string React can write out as it is", () => {
    // React escapes only "</script" in a script's text: the rest reaches the browser as written.
    expect(THEME_INIT_SCRIPT).not.toMatch(/<\/script/i);
  });
});

describe("useTheme", () => {
  it("reads what the script in <head> set", () => {
    os(true);
    runInitScript();
    const { result } = renderHook(() => useTheme());
    expect(result.current).toMatchObject({ preference: "system", resolved: "dark" });
  });

  it("stores a choice and applies it at once, and forgets it again for System", () => {
    os(true);
    runInitScript();
    const { result } = renderHook(() => useTheme());

    act(() => result.current.setPreference("light"));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(root.classList.contains("dark")).toBe(false);
    expect(root.dataset.themePref).toBe("light");
    expect(result.current).toMatchObject({ preference: "light", resolved: "light" });

    act(() => result.current.setPreference("system"));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
    expect(result.current).toMatchObject({ preference: "system", resolved: "dark" });
  });

  it("switches with transitions off for one frame", () => {
    os(false);
    runInitScript();
    const frame = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(1);
    const { result } = renderHook(() => useTheme());

    act(() => result.current.setPreference("dark"));
    expect(root.classList.contains("theme-switching")).toBe(true);
    frame.mock.calls[0][0](0);
    expect(root.classList.contains("theme-switching")).toBe(false);
    expect(root.classList.contains("dark")).toBe(true);
  });

  it("follows the OS while on System, and not after a choice", () => {
    const system = os(false);
    runInitScript();
    const { result } = renderHook(() => useTheme());

    act(() => system.switchTo("dark"));
    expect(result.current.resolved).toBe("dark");
    expect(root.classList.contains("dark")).toBe(true);

    act(() => result.current.setPreference("light"));
    act(() => system.switchTo("light"));
    act(() => system.switchTo("dark"));
    expect(result.current).toMatchObject({ preference: "light", resolved: "light" });
  });

  it("takes up a choice made in another tab", () => {
    os(false);
    runInitScript();
    const { result } = renderHook(() => useTheme());

    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    act(() => window.dispatchEvent(new StorageEvent("storage", { key: THEME_STORAGE_KEY, newValue: "dark" })));
    expect(result.current).toMatchObject({ preference: "dark", resolved: "dark" });
  });

  it("works with a matchMedia double that has no listeners", () => {
    os(true, { listeners: false });
    runInitScript();
    const { result, unmount } = renderHook(() => useTheme());
    expect(result.current.resolved).toBe("dark");
    expect(unmount).not.toThrow();
  });
});
