import { describe, expect, it } from "vitest";
import vercel from "../../vercel.json";

// Vercel adds ORIGIN_SECRET to the requests it proxies to the API, which tells them from requests
// sent to Render directly (backend: services/rate_limit.py). That happens on Vercel's edge, not
// here, so these check the route that asks for it.
const [route] = vercel.routes;

describe("vercel.json", () => {
  it("covers every path the /api rewrite proxies, and nothing else", () => {
    const src = new RegExp(route.src);
    const proxied = ["/api", "/api/v1/health", "/api/v1/runs/0b1c/claims"];
    const pages = ["/", "/check", "/apiary", "/runs/api", "/runs/x/api/v1"];

    expect(proxied.filter((path) => src.test(path))).toEqual(proxied);
    expect(pages.filter((path) => src.test(path))).toEqual([]);
  });

  it("replaces an x-origin-secret the visitor sent with ORIGIN_SECRET", () => {
    expect(route.transforms).toEqual([
      {
        type: "request.headers",
        op: "set",
        target: { key: "x-origin-secret" },
        args: "$ORIGIN_SECRET",
        env: ["ORIGIN_SECRET"],
      },
    ]);
  });

  it("goes on to the Next.js rewrite instead of ending the routing there", () => {
    expect(route.continue).toBe(true);
  });
});
