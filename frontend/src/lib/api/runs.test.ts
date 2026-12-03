import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

/** The module picks its backend when it is first imported, from the inlined NEXT_PUBLIC_API_MOCK. */
async function load(mock: "true" | "false") {
  vi.stubEnv("NEXT_PUBLIC_API_MOCK", mock);
  return import("./runs");
}

describe("runsApi on the real API", () => {
  it("still serves the example run from the engine fixtures shipped with the app", async () => {
    const fetch = vi.fn(() => Promise.reject(new Error("the example must not touch the network")));
    vi.stubGlobal("fetch", fetch);
    const { runsApi } = await load("false");

    expect((await runsApi.getRun("example-pendulum")).status).toBe("completed");
    expect(await runsApi.getFlags("example-pendulum")).toHaveLength(3);
    expect((await runsApi.getDocument("example-pendulum")).elements.length).toBeGreaterThan(0);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("asks the API for every other run", async () => {
    const run = { id: "7153186b-1269-6cbd-e69b-a714bf525f83", status: "computing" };
    const fetch = vi.fn(() => Promise.resolve(new Response(JSON.stringify(run), { status: 200 })));
    vi.stubGlobal("fetch", fetch);
    const { runsApi } = await load("false");

    expect(await runsApi.getRun(run.id)).toEqual(run);
    expect(fetch).toHaveBeenCalledWith(`/api/v1/runs/${run.id}`, expect.anything());
  });
});

describe("runsApi on the typed fake", () => {
  it("reports a run this browser tab does not know as missing, the way the API does", async () => {
    const { runsApi } = await load("true");
    const { ApiError } = await import("./runs-http");

    const error: unknown = await runsApi.getRun("no-such-run").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as InstanceType<typeof ApiError>).problem.status).toBe(404);
  });
});
