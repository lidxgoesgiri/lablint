import { describe, expect, it } from "vitest";
import { apiMock, apiOrigin } from "./env";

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
