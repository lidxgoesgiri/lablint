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
    expect(await runsApi.getMatches("example-pendulum")).toHaveLength(4);
    const exampleDoc = await runsApi.getDocument("example-pendulum");
    expect(exampleDoc.elements.length).toBeGreaterThan(0);
    expect(exampleDoc.source.filename).toBe("demo-pendulum.docx");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("serves each report of the demo batch from its own seeded fixture", async () => {
    const fetch = vi.fn(() => Promise.reject(new Error("a seeded report must not touch the network")));
    vi.stubGlobal("fetch", fetch);
    const { runsApi } = await load("false");

    expect((await runsApi.getRun("demo-batch-bandul-01")).status).toBe("completed");
    expect((await runsApi.getFlags("demo-batch-bandul-01")).map((f) => f.check)).toEqual(["B-01", "H-01"]);
    expect((await runsApi.getFlags("demo-batch-bandul-07")).map((f) => f.check)).toEqual(["B-02"]);
    expect((await runsApi.getMatches("demo-batch-bandul-07"))?.map((m) => [m.quantity, m.stat])).toContainEqual(["T", "mean"]);
    expect((await runsApi.getDocument("demo-batch-bandul-07")).source.filename).toBe("bandul-07.docx");
    expect((await runsApi.getClaims("demo-batch-bandul-07")).graph.claims.length).toBeGreaterThan(0);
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

  it("knows only the 20 reports of the demo batch, not every address that looks like one", async () => {
    const { runsApi } = await load("true");
    const { ApiError } = await import("./runs-http");

    expect((await runsApi.getRun("demo-batch-bandul-20")).status).toBe("completed");
    for (const id of ["demo-batch-bandul-21", "demo-batch-", "demo-batch-../demo-batch"]) {
      expect(await runsApi.getRun(id).catch((e: unknown) => e)).toBeInstanceOf(ApiError);
    }
  });

  it("lists all four lab profiles including General physics lab", async () => {
    const { runsApi } = await load("true");
    const labs = await runsApi.listLabs();
    expect(labs.map((l) => l.id)).toEqual(["pendulum", "ohms_law", "density", "general"]);
  });
});
