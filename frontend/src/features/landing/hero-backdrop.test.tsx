import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HeroBackdrop } from "./hero-backdrop";

afterEach(cleanup);

describe("HeroBackdrop", () => {
  it("is still, even on a device that gets the particle field: the page draws that, not the hero", () => {
    window.matchMedia = vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })) as never;
    Object.defineProperty(navigator, "hardwareConcurrency", { value: 8, configurable: true });
    const { container } = render(<HeroBackdrop />);
    // hero-section.tsx moves this layer while the hero scrolls away.
    expect(container.querySelector("[data-hero='backdrop']")).not.toBeNull();
    expect(container.querySelector("canvas")).toBeNull();
  });
});
