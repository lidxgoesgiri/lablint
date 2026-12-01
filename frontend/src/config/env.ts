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
