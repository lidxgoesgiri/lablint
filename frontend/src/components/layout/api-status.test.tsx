import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api/client";
import { ApiStatus } from "./api-status";

vi.mock("@/lib/api/client", () => ({ api: { GET: vi.fn() } }));

function renderStatus() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ApiStatus />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.mocked(api.GET).mockReset();
});

describe("ApiStatus", () => {
  it("shows the status from /api/v1/health", async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: { status: "ok" } } as never);
    renderStatus();
    expect(await screen.findByText("API: ok")).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/api/v1/health");
  });

  it("shows unreachable when the request fails", async () => {
    vi.mocked(api.GET).mockResolvedValue({ error: { title: "Bad Gateway" } } as never);
    renderStatus();
    expect(await screen.findByText("API: unreachable")).toBeTruthy();
  });
});
