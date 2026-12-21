import { useSyncExternalStore } from "react";
import { DARK_QUERY, THEME_COLOR, THEME_STORAGE_KEY, type ResolvedTheme, type ThemePreference } from "./theme-script";

export type { ResolvedTheme, ThemePreference } from "./theme-script";

function asPreference(value: string | null | undefined): ThemePreference {
  return value === "light" || value === "dark" ? value : "system";
}

function stored(): ThemePreference {
  try {
    return asPreference(localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    return "system";
  }
}

function apply(preference: ThemePreference) {
  const root = document.documentElement;
  const dark = preference === "dark" || (preference === "system" && Boolean(window.matchMedia?.(DARK_QUERY).matches));
  const resolved: ResolvedTheme = dark ? "dark" : "light";
  root.dataset.themePref = preference;
  root.classList.toggle("dark", dark);
  root.style.colorScheme = resolved;
  document.querySelectorAll<HTMLMetaElement>("meta[name=theme-color]").forEach((meta) => (meta.content = THEME_COLOR[resolved]));
}

// The <html> element is the store: the script in <head> fills it before React runs.
const listeners = new Set<() => void>();
let media: MediaQueryList | undefined;

function notify() {
  listeners.forEach((listener) => listener());
}

function followSystem() {
  if (asPreference(document.documentElement.dataset.themePref) !== "system") return;
  apply("system");
  notify();
}

function followOtherTab(event: StorageEvent) {
  // A null key means the whole storage was cleared.
  if (event.key !== THEME_STORAGE_KEY && event.key !== null) return;
  apply(stored());
  notify();
}

function subscribe(listener: () => void) {
  if (listeners.size === 0) {
    media = window.matchMedia?.(DARK_QUERY);
    // Optional: some test doubles of matchMedia have no listeners.
    media?.addEventListener?.("change", followSystem);
    window.addEventListener("storage", followOtherTab);
  }
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (listeners.size > 0) return;
    media?.removeEventListener?.("change", followSystem);
    window.removeEventListener("storage", followOtherTab);
  };
}

function snapshot(): string {
  const root = document.documentElement;
  return `${asPreference(root.dataset.themePref)} ${root.classList.contains("dark") ? "dark" : "light"}`;
}

/** Stores the reader's choice and switches the page to it at once. */
export function setThemePreference(preference: ThemePreference) {
  try {
    if (preference === "system") localStorage.removeItem(THEME_STORAGE_KEY);
    else localStorage.setItem(THEME_STORAGE_KEY, preference);
  } catch {
    // Storage can be refused (private browsing): the choice then lasts until the page closes.
  }
  const root = document.documentElement;
  // Transitions off for one frame, so every color on a long page changes together.
  root.classList.add("theme-switching");
  apply(preference);
  void root.offsetWidth; // computes the new colors while transitions are still off
  requestAnimationFrame(() => root.classList.remove("theme-switching"));
  notify();
}

/**
 * The theme preference and the theme on screen. The server renders the dark theme's values; the
 * client switches after hydration, so markup that depends on them never disagrees. The menu's
 * icon does not wait for that: CSS picks it from `data-theme-pref` (globals.css).
 */
export function useTheme(): { preference: ThemePreference; resolved: ResolvedTheme; setPreference: (preference: ThemePreference) => void } {
  const [preference, resolved] = useSyncExternalStore(subscribe, snapshot, () => "system dark").split(" ") as [
    ThemePreference,
    ResolvedTheme,
  ];
  return { preference, resolved, setPreference: setThemePreference };
}
