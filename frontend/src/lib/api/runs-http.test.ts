import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

type Sent = { method: string; url: string; headers: Record<string, string> };

/**
 * Stubs the two network calls of an upload and records them: the slot (fetch) and the file body (XHR).
 * `answer` is what the API says to the file body.
 */
function network(answer = { status: 200, responseText: "" }) {
  const slotRequests: { url: string; body: Record<string, unknown> }[] = [];
  const puts: Sent[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init: RequestInit) => {
      slotRequests.push({ url, body: JSON.parse(String(init.body)) as Record<string, unknown> });
      const slot = { id: "upload-1", upload_url: "/api/v1/uploads/upload-1?token=t" };
      return Promise.resolve(new Response(JSON.stringify(slot), { status: 201 }));
    }),
  );
  vi.stubGlobal(
    "XMLHttpRequest",
    class {
      status = answer.status;
      responseText = answer.responseText;
      upload = {};
      onload: () => void = () => {};
      private sent: Sent = { method: "", url: "", headers: {} };
      open(method: string, url: string) {
        this.sent = { method, url, headers: {} };
      }
      setRequestHeader(name: string, value: string) {
        this.sent.headers[name] = value;
      }
      send() {
        puts.push(this.sent);
        this.onload();
      }
    },
  );
  return { slotRequests, puts };
}

describe("upload", () => {
  it("declares a content type the API accepts when the browser gives none, and sends the file with the same one", async () => {
    const { slotRequests, puts } = network();
    const { httpRunsApi } = await import("./runs-http");

    // Windows often reports no type at all for a CSV.
    await httpRunsApi.upload(new File(["t;x"], "data.csv", { type: "" }));

    expect(slotRequests[0].body).toMatchObject({ filename: "data.csv", content_type: "text/csv", size: 3 });
    expect(puts[0].headers["Content-Type"]).toBe("text/csv");
  });

  it("keeps the type the browser reports", async () => {
    const { slotRequests, puts } = network();
    const { httpRunsApi } = await import("./runs-http");

    await httpRunsApi.upload(new File(["%PDF"], "report.pdf", { type: "application/pdf" }));

    expect(slotRequests[0].body.content_type).toBe("application/pdf");
    expect(puts[0].headers["Content-Type"]).toBe("application/pdf");
  });

  it("sends the file through the rewrite when no public API origin is set", async () => {
    const { puts } = network();
    const { httpRunsApi } = await import("./runs-http");

    await httpRunsApi.upload(new File(["x"], "report.docx"));

    expect(puts[0]).toMatchObject({ method: "PUT", url: "/api/v1/uploads/upload-1?token=t" });
  });

  it("sends the file straight to the API origin when one is set", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_ORIGIN", "https://api.example.com");
    const { puts } = network();
    const { httpRunsApi } = await import("./runs-http");

    await httpRunsApi.upload(new File(["x"], "report.docx"));

    expect(puts[0].url).toBe("https://api.example.com/api/v1/uploads/upload-1?token=t");
  });

  it("keeps the API's own words when it refuses the file", async () => {
    const problem = {
      type: "about:blank",
      title: "Payload Too Large",
      status: 413,
      detail: "The file is larger than declared.",
      code: "file_rejected.too_large",
    };
    network({ status: 413, responseText: JSON.stringify(problem) });
    const { httpRunsApi, ApiError } = await import("./runs-http");

    const error: unknown = await httpRunsApi.upload(new File(["x"], "report.docx")).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as InstanceType<typeof ApiError>).message).toBe("The file is larger than declared.");
    expect((error as InstanceType<typeof ApiError>).problem).toMatchObject({ status: 413, code: "file_rejected.too_large" });
  });

  it("says the upload failed when a refusal of the file carries no words", async () => {
    network({ status: 502, responseText: "<html><title>Bad Gateway</title></html>" });
    const { httpRunsApi } = await import("./runs-http");

    await expect(httpRunsApi.upload(new File(["x"], "report.docx"))).rejects.toThrow("Upload failed");
  });
});

describe("wake", () => {
  it("asks the API at its own address, one request at a time", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_ORIGIN", "https://api.example.com");
    const fetch = vi.fn(() => Promise.resolve(new Response("{}")));
    vi.stubGlobal("fetch", fetch);
    const { httpRunsApi } = await import("./runs-http");

    expect(await Promise.all([httpRunsApi.wake(), httpRunsApi.wake()])).toEqual([true, true]);
    expect(fetch.mock.calls).toEqual([["https://api.example.com/api/v1/health"]]);
    await httpRunsApi.wake();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("says so when its host refuses", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    const { httpRunsApi } = await import("./runs-http");
    expect(await httpRunsApi.wake()).toBe(false);
  });
});

describe("getClaims", () => {
  it("returns the graph together with the items the API left out of it", async () => {
    const graph = { version: 1, quantities: [], formulas: [], claims: [], statements: [] };
    const rejected_items = [
      { kind: "quantity", reason: "ambiguous_number", detail: "L 1.2 can be read two ways", item: { name: "L", anchor_id: "p-6" } },
    ];
    const body = { version: 1, source: "extracted", confirmed: false, graph, rejected_items };
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }))));
    const { httpRunsApi } = await import("./runs-http");

    expect(await httpRunsApi.getClaims("run-1")).toEqual({ graph, rejected: rejected_items });
  });
});

describe("getMatches", () => {
  const answer = (body: unknown) =>
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }))));

  it("returns the results that came out as the report states them", async () => {
    const match = {
      ...{ quantity: "T", stat: "mean", value: 1.838, decimals: 3, unit: "s", computed: 1.8375, exact: true },
      anchor: { id: "p-7" },
    };
    answer([match]);
    const { httpRunsApi } = await import("./runs-http");

    expect(await httpRunsApi.getMatches("run-1")).toEqual([match]);
    expect(fetch).toHaveBeenCalledWith("/api/v1/runs/run-1/matches", expect.anything());
  });

  it("returns null for a run that was checked before the API kept them", async () => {
    answer(null);
    const { httpRunsApi } = await import("./runs-http");

    expect(await httpRunsApi.getMatches("run-1")).toBeNull();
  });
});

describe("errors", () => {
  const answer = (body: string, status: number) =>
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(body, { status }))));

  it("keeps the API's own words and status when it sends a problem", async () => {
    answer(JSON.stringify({ type: "about:blank", title: "Not Found", status: 404, detail: "No run with this ID." }), 404);
    const { httpRunsApi, ApiError } = await import("./runs-http");

    const error: unknown = await httpRunsApi.getRun("run-1").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as InstanceType<typeof ApiError>).message).toBe("No run with this ID.");
    expect((error as InstanceType<typeof ApiError>).problem.status).toBe(404);
  });

  it("says the server is not answering when a proxy answers with a page instead of a problem", async () => {
    answer("<html><title>Bad Gateway</title></html>", 502);
    const { httpRunsApi } = await import("./runs-http");

    await expect(httpRunsApi.listLabs()).rejects.toThrow("The server is not answering right now. Try again in a moment.");
  });

  it("names the status of any other error that comes without a problem", async () => {
    answer("<html><title>Blocked</title></html>", 403);
    const { httpRunsApi } = await import("./runs-http");

    await expect(httpRunsApi.listLabs()).rejects.toThrow("The server answered with an error (403). Try again in a moment.");
  });

  it("says the server could not be reached when the request never arrives", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    const { httpRunsApi } = await import("./runs-http");

    await expect(httpRunsApi.listLabs()).rejects.toThrow("The server could not be reached. Check your connection and try again.");
  });
});
