import { describe, expect, it } from "vitest";
import { apiOrigin } from "./env";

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
