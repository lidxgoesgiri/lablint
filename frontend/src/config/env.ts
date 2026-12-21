// Server-only settings, read by next.config.ts. API_ORIGIN has no NEXT_PUBLIC_ prefix,
// so it is never inlined into the browser bundle.

const DEV_API_ORIGIN = "http://localhost:8000";

export function apiOrigin(env: NodeJS.ProcessEnv = process.env): string {
  // Vercel is the only production host (PRD 12.7): fail its build loudly instead of proxying to localhost.
  const raw = env.API_ORIGIN || (env.VERCEL ? "" : DEV_API_ORIGIN);
  if (!raw) {
    throw new Error("API_ORIGIN is required, e.g. https://lablint-api.onrender.com");
  }
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new Error(`API_ORIGIN is not a valid URL: ${raw}`);
  }
  if (!["http:", "https:"].includes(url.protocol) || url.pathname !== "/" || url.search || url.hash) {
    throw new Error(`API_ORIGIN must be an http(s) origin without a path: ${raw}`);
  }
  return url.origin;
}

/**
 * Whether the app pages run on the typed fake instead of the API. next.config.ts inlines the
 * answer as NEXT_PUBLIC_API_MOCK. Saying where the API is turns the fake off, so a deployment
 * cannot ship it by accident; setting NEXT_PUBLIC_API_MOCK to "true" or "false" overrides that.
 */
export function apiMock(env: NodeJS.ProcessEnv = process.env): "true" | "false" {
  const forced = env.NEXT_PUBLIC_API_MOCK;
  if (forced === "true" || forced === "false") return forced;
  return env.API_ORIGIN || env.VERCEL ? "false" : "true";
}

/** Where the browser sends upload files (NEXT_PUBLIC_API_ORIGIN, see lib/api/runs-http.ts), as an origin. */
function uploadOrigin(env: NodeJS.ProcessEnv): string {
  try {
    return new URL(env.NEXT_PUBLIC_API_ORIGIN ?? "").origin;
  } catch {
    return "";
  }
}

/**
 * The Content-Security-Policy of every page (next.config.ts). Scripts may run inline: Next streams
 * its own inline scripts into each page (the page's data, Suspense), which only 'unsafe-inline' or a
 * per-request nonce allows, and a nonce would render every page per request instead of from the
 * prerendered shell. A hash for the theme script would switch 'unsafe-inline' off and block them.
 */
export function contentSecurityPolicy(env: NodeJS.ProcessEnv = process.env): string {
  const dev = env.NODE_ENV === "development";
  const upload = uploadOrigin(env);
  // Vercel's toolbar and comments on preview deployments (vercel.com/docs/vercel-toolbar/managing-toolbar).
  const preview = env.VERCEL_ENV === "preview";
  const toolbar = (sources: string) => (preview ? ` ${sources}` : "");
  return [
    "default-src 'self'",
    // The dev server evaluates code for hot reload; a production build never does.
    `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}${toolbar("https://vercel.live")}`,
    // Motion and GSAP animate through style attributes.
    `style-src 'self' 'unsafe-inline'${toolbar("https://vercel.live")}`,
    `img-src 'self' data: blob:${toolbar("https://vercel.live https://vercel.com")}`,
    `font-src 'self'${toolbar("https://vercel.live https://assets.vercel.com")}`,
    `connect-src 'self'${upload ? ` ${upload}` : ""}${toolbar("https://vercel.live wss://ws-us3.pusher.com")}`,
    ...(preview ? ["frame-src https://vercel.live"] : []),
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}
