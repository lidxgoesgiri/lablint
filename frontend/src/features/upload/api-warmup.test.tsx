import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, waitFor } from "@testing-library/react";
import { afterAll, afterEach, expect, it, vi } from "vitest";
import { ApiWarmup } from "./api-warmup";

vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_MOCK", "false");
  vi.stubEnv("NEXT_PUBLIC_API_ORIGIN", "https://api.example.com");
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
afterAll(() => vi.unstubAllEnvs());

it("wakes the API, asks it for the labs and then the models, and keeps the answers for the upload page", async () => {
  const asked: string[] = [];
  const labs = [{ id: "pendulum", title: "Simple pendulum" }];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      asked.push(url);
      return Promise.resolve(new Response(JSON.stringify(url === "/api/v1/labs" ? labs : [])));
    }),
  );
  const client = new QueryClient();
  render(
    <QueryClientProvider client={client}>
      <ApiWarmup />
    </QueryClientProvider>,
  );

  // One request at a time: a sleeping host answers the first one only once it is awake.
  await waitFor(() => expect(asked).toEqual(["https://api.example.com/api/v1/health", "/api/v1/labs", "/api/v1/models"]));
  expect(client.getQueryData(["labs"])).toEqual(labs);
});
