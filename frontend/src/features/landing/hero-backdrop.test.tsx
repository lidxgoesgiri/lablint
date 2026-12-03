import { act, cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HeroBackdrop } from "./hero-backdrop";

/** Tells the backdrop whether the hero is on screen, the way the browser would. */
let scrollTo: (entries: { isIntersecting: boolean }[]) => void = () => {};

/** What the browser reports about the device the page runs on. */
function device({ reducedMotion = false, cores = 8 } = {}) {
  window.matchMedia = vi.fn((query: string) => ({
    matches: reducedMotion && query.includes("prefers-reduced-motion"),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  })) as never;
  Object.defineProperty(navigator, "hardwareConcurrency", { value: cores, configurable: true });
  window.IntersectionObserver = class {
    constructor(callback: typeof scrollTo) {
      scrollTo = callback;
    }
    observe() {}
    disconnect() {}
  } as never;
  window.ResizeObserver = class {
    observe() {}
    disconnect() {}
  } as never;
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("HeroBackdrop", () => {
  it("leaves reduced motion with the still background: there is no canvas to draw on", () => {
    device({ reducedMotion: true });
    const { container } = render(<HeroBackdrop />);
    expect(container.querySelector("[data-hero='backdrop']")).not.toBeNull();
    expect(container.querySelector("canvas")).toBeNull();
  });

  it("leaves a weak device with the still background", () => {
    device({ cores: 4 });
    const { container } = render(<HeroBackdrop />);
    expect(container.querySelector("canvas")).toBeNull();
  });

  it("runs its loop only while the hero is on screen", () => {
    device();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as never);
    const request = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(7);
    const cancel = vi.spyOn(window, "cancelAnimationFrame");
    render(<HeroBackdrop />);
    expect(request).not.toHaveBeenCalled();

    act(() => scrollTo([{ isIntersecting: true }]));
    expect(request).toHaveBeenCalledTimes(1);

    act(() => scrollTo([{ isIntersecting: false }]));
    expect(cancel).toHaveBeenLastCalledWith(7);
    expect(request).toHaveBeenCalledTimes(1);
  });
});
