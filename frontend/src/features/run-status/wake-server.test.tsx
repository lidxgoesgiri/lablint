import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadForm } from "@/features/upload/upload-form";
import { WakeServer } from "./wake-server";

vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_MOCK", "false");
  vi.stubEnv("NEXT_PUBLIC_API_ORIGIN", "https://api.example.com");
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
afterAll(() => vi.unstubAllEnvs());

const HEALTH = "https://api.example.com/api/v1/health";
const LABS = [{ id: "pendulum", title: "Simple pendulum" }];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
/** What the host answers in place of an API that is asleep. */
const refusal = () => new Response("<!DOCTYPE html><title>Just a moment...</title>", { status: 429 });
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const button = () => screen.queryByRole("link", { name: "Wake the server" });

/**
 * The upload page in front of a host that refuses the rewrite until `server.awake`. With `wakes`, it
 * lets the visitor's own request through, and holds that one until the API is up.
 */
function page(server: { awake: boolean; wakes?: boolean }) {
  const asked: string[] = [];
  const up = () =>
    new Promise<Response>((resolve) => {
      const id = setInterval(() => {
        if (!server.awake) return;
        clearInterval(id);
        resolve(json({ status: "ok" }));
      }, 100);
    });
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      asked.push(url);
      // A refusal comes without the API's CORS header, so all the page gets is an error.
      if (url === HEALTH) return server.wakes ? up() : Promise.reject(new TypeError("Failed to fetch"));
      if (!server.awake) return Promise.resolve(refusal());
      if (url === "/api/v1/labs") return Promise.resolve(json(LABS));
      if (url === "/api/v1/models") return Promise.resolve(json([]));
      return Promise.resolve(json({ type: "about:blank", title: "Too Many Requests", status: 429, code: "rate_limited" }, 429));
    }),
  );
  const tab = { close: vi.fn() };
  const open = vi.fn<(url: string) => typeof tab | null>(() => tab);
  vi.stubGlobal("open", open);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <WakeServer />
      <UploadForm />
    </QueryClientProvider>,
  );
  return { asked, open, tab };
}

describe("WakeServer", () => {
  it("says nothing while the server answers", async () => {
    const { asked } = page({ awake: true });
    await wait(20_000);
    expect(screen.getByRole("radio", { name: "Simple pendulum" })).toBeTruthy();
    expect(button()).toBeNull();
    expect(asked).not.toContain(HEALTH);
  });

  it("wakes the server from the visitor's own browser, and goes on by itself when it is up", async () => {
    const server = { awake: false, wakes: true };
    const { asked, open } = page(server);
    await wait(50_000);
    expect(screen.getByText("The server is waking up.")).toBeTruthy();
    expect(button()).toBeNull();
    // The host refuses a second request while the first one wakes the API.
    expect(asked.filter((url) => url === HEALTH)).toHaveLength(1);

    server.awake = true;
    await wait(4000);
    expect(screen.getByRole("radio", { name: "Simple pendulum" })).toBeTruthy();
    expect(screen.queryByText("The server is waking up.")).toBeNull();
    expect(open).not.toHaveBeenCalled();
  });

  it("offers the server's address when it is not up after two minutes, and still goes on once it is", async () => {
    const server = { awake: false, wakes: true };
    page(server);
    await wait(130_000);
    expect(button()).toBeTruthy();

    server.awake = true;
    await wait(21_000);
    expect(screen.getByRole("radio", { name: "Simple pendulum" })).toBeTruthy();
    expect(button()).toBeNull();
  });

  it("offers the server's address when the host refuses the browser too, and goes on by itself when it is up", async () => {
    const server = { awake: false };
    const { open, tab } = page(server);
    await wait(500);
    expect(button()?.getAttribute("href")).toBe(HEALTH);

    fireEvent.click(button()!);
    expect(open.mock.calls.map(([url]) => url)).toEqual([HEALTH]);
    expect(button()).toBeNull();
    expect(screen.getByText("The server is waking up.")).toBeTruthy();

    // The start takes a while, and the page must not give up in the meantime.
    await wait(60_000);
    expect(screen.getByText("The server is waking up.")).toBeTruthy();
    expect(tab.close).not.toHaveBeenCalled();

    server.awake = true;
    await wait(4000);
    expect(screen.getByRole("radio", { name: "Simple pendulum" })).toBeTruthy();
    expect(screen.queryByText("The server is waking up.")).toBeNull();
    expect(tab.close).toHaveBeenCalledOnce();
  });

  it("goes on when the server comes up without the visitor", async () => {
    const server = { awake: false };
    const { asked } = page(server);
    await wait(500);
    expect(button()).toBeTruthy();
    // A refused request wakes nothing, so there is no point in asking often.
    const before = asked.length;
    await wait(60_000);
    expect(asked.length - before).toBeLessThanOrEqual(4);

    server.awake = true;
    await wait(21_000);
    expect(screen.getByRole("radio", { name: "Simple pendulum" })).toBeTruthy();
    expect(button()).toBeNull();
  });

  it("offers the address again after the click, and starts over when the server stays down", async () => {
    const { asked, open } = page({ awake: false });
    await wait(500);
    fireEvent.click(button()!);
    fireEvent.click(screen.getByRole("link", { name: "Open it again" }));
    expect(open).toHaveBeenCalledTimes(2);

    await wait(130_000);
    expect(button()).toBeTruthy();
    // Back to asking now and then: a page left open must not go on every three seconds.
    const before = asked.length;
    await wait(60_000);
    expect(asked.length - before).toBeLessThanOrEqual(4);
  });

  it("leaves the click to the browser when no tab could be opened", async () => {
    const { open } = page({ awake: false });
    open.mockReturnValue(null);
    await wait(500);
    // fireEvent returns false when the click was prevented.
    expect(fireEvent.click(button()!)).toBe(true);
  });

  it("shows up when the server fell asleep over an open form, which keeps its file", async () => {
    const server = { awake: true };
    page(server);
    await wait(500);
    const report = new File(["report"], "report.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Lab report"), { target: { files: [report] } });
    fireEvent.click(screen.getByRole("radio", { name: "Simple pendulum" }));
    fireEvent.click(screen.getByLabelText("I understand, and my upload contains no personal data."));

    server.awake = false;
    fireEvent.click(screen.getByRole("button", { name: "Check my report" }));
    await wait(500);
    expect(screen.getByRole("alert").textContent).toContain("The server is asleep");
    fireEvent.click(button()!);
    server.awake = true;
    await wait(4000);
    expect(screen.queryByText("The server is waking up.")).toBeNull();
    expect(screen.getByText("report.pdf")).toBeTruthy();
  });

  it("does not take the API's own limit for a server that is asleep", async () => {
    const server = { awake: true };
    page(server);
    await wait(500);
    fireEvent.change(screen.getByLabelText("Lab report"), { target: { files: [new File(["x"], "report.pdf", { type: "application/pdf" })] } });
    fireEvent.click(screen.getByRole("radio", { name: "Simple pendulum" }));
    fireEvent.click(screen.getByLabelText("I understand, and my upload contains no personal data."));
    fireEvent.click(screen.getByRole("button", { name: "Check my report" }));
    await wait(500);
    expect(screen.getByRole("alert").textContent).toBe("Too Many Requests");
    expect(button()).toBeNull();
  });
});
