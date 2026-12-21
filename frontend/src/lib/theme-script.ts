// The parts of the theme that the server needs as well: the root layout (a Server Component)
// renders the script below, so nothing here may import React. The client side is lib/theme.ts.

/** What the reader picked in the theme menu. "system" follows the OS. */
export type ThemePreference = "system" | "light" | "dark";
/** The theme on screen. */
export type ResolvedTheme = "light" | "dark";

export const THEME_STORAGE_KEY = "lablint.theme";
export const DARK_QUERY = "(prefers-color-scheme: dark)";
/** --background of each theme, for the browser chrome around the page. */
export const THEME_COLOR: Record<ResolvedTheme, string> = { dark: "#0c0b0a", light: "#faf8f5" };

/**
 * Runs inline in <head> (app/layout.tsx), before the first paint, so a page never shows the other
 * theme first. It does what `apply` in lib/theme.ts does, without React: keep the two in step.
 */
export const THEME_INIT_SCRIPT = `(function(){var d=document.documentElement,p="system";try{var s=localStorage.getItem("${THEME_STORAGE_KEY}");if(s==="light"||s==="dark")p=s}catch(e){}var k=p==="dark"||(p==="system"&&!!window.matchMedia&&matchMedia("${DARK_QUERY}").matches),t=k?"dark":"light";d.dataset.themePref=p;d.classList.toggle("dark",k);d.style.colorScheme=t;document.querySelectorAll("meta[name=theme-color]").forEach(function(m){m.content=t==="dark"?"${THEME_COLOR.dark}":"${THEME_COLOR.light}"})})()`;
