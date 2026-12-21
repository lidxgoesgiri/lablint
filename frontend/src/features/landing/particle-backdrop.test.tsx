import { act, cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { setThemePreference } from "@/lib/theme";
import { ParticleBackdrop, withAlpha } from "./particle-backdrop";

/** What the browser reports about the device the page runs on. */
function device({ reducedMotion = false, cores = 8 } = {}) {
  window.matchMedia = vi.fn((query: string) => ({
    matches: reducedMotion && query.includes("prefers-reduced-motion"),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  })) as never;
  Object.defineProperty(navigator, "hardwareConcurrency", { value: cores, configurable: true });
  window.ResizeObserver = class {
    observe() {}
    disconnect() {}
  } as never;
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ParticleBackdrop", () => {
  it("leaves reduced motion with the plain page: there is no canvas to draw on", () => {
    device({ reducedMotion: true });
    const { container } = render(<ParticleBackdrop />);
    expect(container.querySelector("canvas")).toBeNull();
  });

  it("leaves a weak device with the plain page", () => {
    device({ cores: 4 });
    const { container } = render(<ParticleBackdrop />);
    expect(container.querySelector("canvas")).toBeNull();
  });

  it("runs its loop from the start, wherever the page is scrolled, and stops it when the page goes", () => {
    device();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as never);
    const request = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(7);
    const cancel = vi.spyOn(window, "cancelAnimationFrame");
    const { container, unmount } = render(<ParticleBackdrop />);
    expect(container.querySelector("canvas")).not.toBeNull();
    expect(request).toHaveBeenCalledTimes(1);

    unmount();
    expect(cancel).toHaveBeenLastCalledWith(7);
  });

  it("recolors the field when the theme changes, without starting it over", () => {
    device();
    const tokens: Record<string, string> = { "--particle-bright": "#635b52", "--particle-dim": "#9c9388" };
    vi.spyOn(window, "getComputedStyle").mockImplementation(
      () => ({ getPropertyValue: (name: string) => tokens[name] ?? "", fontFamily: "monospace" }) as never,
    );
    // A window-sized canvas, so the field has glyphs and beams to draw.
    window.ResizeObserver = class {
      constructor(private readonly resize: () => void) {}
      observe() {
        this.resize();
      }
      disconnect() {}
    } as never;
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(800);
    vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(600);
    const stops: string[] = [];
    const ctx = {
      fillStyle: "",
      createLinearGradient: () => ({ addColorStop: (_at: number, color: string) => stops.push(color) }),
      ...Object.fromEntries(["clearRect", "scale", "beginPath", "moveTo", "lineTo", "stroke", "fillText"].map((name) => [name, vi.fn()])),
    };
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(ctx as never);
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => frames.push(callback));
    const cancel = vi.spyOn(window, "cancelAnimationFrame");
    render(<ParticleBackdrop />);

    act(() => frames.at(-1)!(16));
    expect(ctx.fillStyle).toBe("#9c9388");
    expect(stops).toEqual(expect.arrayContaining(["#635b52", "rgba(99, 91, 82, 0)"]));

    Object.assign(tokens, { "--particle-bright": "#e8dcc7", "--particle-dim": "#b7afa3" });
    act(() => setThemePreference("dark"));
    stops.length = 0;
    // The theme switch schedules a frame of its own; the field's next frame is the one before it.
    act(() => frames.at(-2)!(32));
    expect(ctx.fillStyle).toBe("#b7afa3");
    expect(stops).toEqual(expect.arrayContaining(["#e8dcc7", "rgba(232, 220, 199, 0)"]));
    expect(cancel).not.toHaveBeenCalled();
  });

  it("fades in when a tab opened in the background comes to the front", () => {
    device();
    const ctx = {
      createLinearGradient: () => ({ addColorStop: vi.fn() }),
      ...Object.fromEntries(["clearRect", "scale", "beginPath", "moveTo", "lineTo", "stroke", "fillText"].map((name) => [name, vi.fn()])),
    };
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(ctx as never);
    // A background tab holds its animation frames until it is shown.
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => frames.push(callback));
    vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => {});
    const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    const { container } = render(<ParticleBackdrop />);

    hidden.mockReturnValue(false);
    act(() => document.dispatchEvent(new Event("visibilitychange")));
    // The frame held while hidden was cancelled; the one asked for on return runs.
    act(() => frames.at(-1)!(16));
    expect(container.querySelector("canvas")!.className).toContain("opacity-40");
  });

  it("draws no frames while the tab is hidden, and goes on when it is back", () => {
    device();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as never);
    const request = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(7);
    const cancel = vi.spyOn(window, "cancelAnimationFrame");
    render(<ParticleBackdrop />);

    vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    document.dispatchEvent(new Event("visibilitychange"));
    expect(cancel).toHaveBeenLastCalledWith(7);
    expect(request).toHaveBeenCalledTimes(1);

    vi.spyOn(document, "hidden", "get").mockReturnValue(false);
    document.dispatchEvent(new Event("visibilitychange"));
    expect(request).toHaveBeenCalledTimes(2);
  });
});

describe("withAlpha", () => {
  it("writes a #rrggbb token at another alpha, and gives up on anything else", () => {
    expect(withAlpha("#635b52", 0)).toBe("rgba(99, 91, 82, 0)");
    expect(withAlpha("#E8DCC7", 0.5)).toBe("rgba(232, 220, 199, 0.5)");
    expect(withAlpha("oklch(0.5 0.1 20)", 0)).toBe("transparent");
  });
});
