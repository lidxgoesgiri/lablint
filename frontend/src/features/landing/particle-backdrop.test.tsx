import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ParticleBackdrop } from "./particle-backdrop";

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
});
