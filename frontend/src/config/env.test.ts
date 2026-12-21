import { describe, expect, it } from "vitest";
import { apiMock, apiOrigin, contentSecurityPolicy } from "./env";

const env = (vars: Record<string, string>) => vars as unknown as NodeJS.ProcessEnv;

describe("apiOrigin", () => {
  it("returns the origin without a trailing slash", () => {
    expect(apiOrigin(env({ API_ORIGIN: "https://api.example.com/" }))).toBe("https://api.example.com");
  });

  it("falls back to localhost outside Vercel", () => {
    expect(apiOrigin(env({ NODE_ENV: "production" }))).toBe("http://localhost:8000");
  });

  it("is required on Vercel", () => {
    expect(() => apiOrigin(env({ VERCEL: "1" }))).toThrow(/required/);
  });

  it.each(["not a url", "ftp://api.example.com", "https://api.example.com/api"])("rejects %s", (value) => {
    expect(() => apiOrigin(env({ API_ORIGIN: value }))).toThrow(/API_ORIGIN/);
  });
});

describe("apiMock", () => {
  it("uses the fake while nobody has said where the API is", () => {
    expect(apiMock(env({}))).toBe("true");
  });

  it("uses the API once its origin is configured", () => {
    expect(apiMock(env({ API_ORIGIN: "http://localhost:8000" }))).toBe("false");
    expect(apiMock(env({ VERCEL: "1" }))).toBe("false");
  });

  it("lets NEXT_PUBLIC_API_MOCK decide either way", () => {
    expect(apiMock(env({ API_ORIGIN: "http://localhost:8000", NEXT_PUBLIC_API_MOCK: "true" }))).toBe("true");
    expect(apiMock(env({ NEXT_PUBLIC_API_MOCK: "false" }))).toBe("false");
  });

  it("ignores a value that is neither true nor false", () => {
    expect(apiMock(env({ NEXT_PUBLIC_API_MOCK: "yes" }))).toBe("true");
  });
});

describe("contentSecurityPolicy", () => {
  const directives = (policy: string) => Object.fromEntries(policy.split("; ").map((d) => [d.split(" ")[0], d]));

  it("lets a page load from its own origin only, and send files to the API", () => {
    const csp = directives(contentSecurityPolicy(env({ NODE_ENV: "production", NEXT_PUBLIC_API_ORIGIN: "https://api.example.com/" })));
    expect(csp["default-src"]).toBe("default-src 'self'");
    expect(csp["connect-src"]).toBe("connect-src 'self' https://api.example.com");
    expect(csp["script-src"]).toBe("script-src 'self' 'unsafe-inline'");
    expect(csp["object-src"]).toBe("object-src 'none'");
    expect(csp["frame-ancestors"]).toBe("frame-ancestors 'none'");
    expect(csp["base-uri"]).toBe("base-uri 'self'");
  });

  it("names no script hash or nonce, which would turn off 'unsafe-inline' for Next's own inline scripts", () => {
    for (const NODE_ENV of ["production", "development"]) {
      expect(directives(contentSecurityPolicy(env({ NODE_ENV })))["script-src"]).not.toMatch(/'(sha\d+|nonce)-/);
    }
  });

  it("allows eval only in development, where the dev server needs it", () => {
    expect(directives(contentSecurityPolicy(env({ NODE_ENV: "development" })))["script-src"]).toContain("'unsafe-eval'");
    expect(directives(contentSecurityPolicy(env({ NODE_ENV: "production" })))["script-src"]).not.toContain("'unsafe-eval'");
  });

  it("leaves uploads on the page's origin when the API origin is unset or no URL", () => {
    expect(directives(contentSecurityPolicy(env({})))["connect-src"]).toBe("connect-src 'self'");
    expect(directives(contentSecurityPolicy(env({ NEXT_PUBLIC_API_ORIGIN: "not a url" })))["connect-src"]).toBe("connect-src 'self'");
  });

  it("lets Vercel's toolbar run on preview deployments only", () => {
    const preview = contentSecurityPolicy(env({ NODE_ENV: "production", VERCEL_ENV: "preview" }));
    expect(directives(preview)["script-src"]).toBe("script-src 'self' 'unsafe-inline' https://vercel.live");
    expect(directives(preview)["connect-src"]).toBe("connect-src 'self' https://vercel.live wss://ws-us3.pusher.com");
    expect(directives(preview)["frame-src"]).toBe("frame-src https://vercel.live");
    const production = contentSecurityPolicy(env({ NODE_ENV: "production", VERCEL_ENV: "production" }));
    expect(production).not.toContain("vercel.live");
    expect(directives(production)["frame-src"]).toBeUndefined();
  });
});

