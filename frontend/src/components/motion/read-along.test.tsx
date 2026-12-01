import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { ReadAlong, titleRuns } from "./read-along";

// The scroll link needs a real layout. Here only the markup matters.
vi.mock("@/hooks/use-scrub", () => ({ useScrub: () => ({ current: null }) }));

beforeAll(() => {
  window.matchMedia = vi.fn().mockReturnValue({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }) as never;
  window.IntersectionObserver = class {
    observe() {}
    disconnect() {}
  } as never;
});
afterEach(cleanup);

describe("titleRuns", () => {
  it("splits a title into words", () => {
    expect(titleRuns("Every flag can be traced")).toEqual([{ words: ["Every", "flag", "can", "be", "traced"], marked: false }]);
  });

  it("keeps the highlighted phrase as one run, wherever it sits", () => {
    expect(titleRuns("Find the wrong number before your grader does", "wrong number")).toEqual([
      { words: ["Find", "the"], marked: false },
      { words: ["wrong", "number"], marked: true },
      { words: ["before", "your", "grader", "does"], marked: false },
    ]);
    expect(titleRuns("The AI reads. The engine decides.", "decides.")).toEqual([
      { words: ["The", "AI", "reads.", "The", "engine"], marked: false },
      { words: ["decides."], marked: true },
    ]);
  });

  it("ignores a phrase the title does not contain", () => {
    expect(titleRuns("Who it is for", "nobody")).toEqual([{ words: ["Who", "it", "is", "for"], marked: false }]);
  });
});

describe("ReadAlong", () => {
  it("names the heading with the whole title and hides the word spans from assistive technology", () => {
    render(<ReadAlong id="t" text="Find the wrong number before your grader does" highlight="wrong number" />);
    const heading = screen.getByRole("heading", { level: 2, name: "Find the wrong number before your grader does" });
    const words = [...heading.querySelectorAll("[data-word]")];
    // The highlighted phrase is one unit, so its marker stroke fades in with it.
    expect(words.map((word) => word.textContent)).toEqual(["Find", "the", "wrong number", "before", "your", "grader", "does"]);
    expect(words.every((word) => word.getAttribute("aria-hidden") === "true")).toBe(true);
    // What is on screen still reads as the sentence, spaces included.
    expect(heading.textContent).toBe("Find the wrong number before your grader does");
  });
});
