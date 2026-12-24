import { devices, expect, test, type Page } from "@playwright/test";

test("landing page leads to the upload page", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Every number in");
  await page.getByRole("button", { name: "Show the math" }).click();
  await expect(page.getByText("reported →")).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Check a report" }).click();
  await expect(page).toHaveURL(/\/check$/);
});

test("reduced motion keeps every section readable and hydrates cleanly", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  // A server/client markup mismatch surfaces as a page error.
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  for (const name of ["How it works", "Features"]) {
    await page.getByRole("link", { name }).click();
  }
  await expect(page.getByRole("heading", { name: "The AI reads. The engine computes." })).toBeVisible();
  await expect(page.getByText("Explain", { exact: true }).first()).toBeVisible();
  expect(errors).toEqual([]);
  await context.close();
});

test("the trace dialog opens centered, traps Escape and returns focus", async ({ page }) => {
  await page.goto("/");
  const trigger = page.getByRole("button", { name: /Open the trace/ });
  await trigger.scrollIntoViewIfNeeded();
  // Hovering lifts the card with a transform; the dialog must not be positioned inside it.
  await trigger.hover();
  await trigger.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("region", { name: "Calculation trace" })).toBeVisible();
  await expect
    .poll(async () => {
      const box = await dialog.boundingBox();
      const viewport = page.viewportSize();
      return box && viewport ? Math.abs(box.x + box.width / 2 - viewport.width / 2) : Infinity;
    })
    .toBeLessThan(2);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
});

test("crossing the phone breakpoint swaps the pinned workflow for the stacked one", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  const workflow = page.locator("#workflow");
  // GSAP moves the pinned block into a spacer. React needs it back before it removes the block.
  await expect(workflow.locator(".pin-spacer")).toBeAttached();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(workflow.locator("figure")).toHaveCount(4);
  await expect(workflow.locator(".pin-spacer")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("the headline keyword gets a decorative highlight that leaves the text alone", async ({ page }) => {
  await page.goto("/");
  const stroke = page.locator("h1 svg.rough-annotation");
  await expect(stroke.locator("path").first()).toBeAttached();
  await expect(stroke).toHaveAttribute("aria-hidden", "true");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Every number inyour lab report,recomputed.");
  // A narrower viewport shrinks the headline: the stroke has to follow the word.
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() =>
      page.locator("h1").evaluate((h1) => {
        const band = h1.querySelector("span[aria-hidden]")!.getBoundingClientRect();
        const mark = h1.querySelector("svg.rough-annotation path")!.getBoundingClientRect();
        return Math.abs(mark.left - band.left) + Math.abs(mark.right - band.right);
      }),
    )
    .toBeLessThan(24);
});

test("reduced motion gets the highlight without drawing it, and no ambient loops", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  await page.goto("/");
  const path = page.locator("h1 svg.rough-annotation path").first();
  await expect(path).toBeAttached();
  expect(await path.evaluate((el) => (el as SVGPathElement).style.animation)).toBe("");
  // Nothing loops: the page has no canvas to animate either.
  await expect(page.locator("canvas")).toHaveCount(0);
  await context.close();
});

test("the particle field stays behind the whole page and keeps moving down to its end", async ({ page }) => {
  // A machine with four cores or fewer, as in CI, counts as weak and gets no field.
  await page.addInitScript(() => Object.defineProperty(Navigator.prototype, "hardwareConcurrency", { get: () => 8 }));
  await page.goto("/");
  const field = page.locator("canvas");
  // Everything drawn on the canvas, as one number that changes with every frame.
  const frame = () =>
    field.evaluate((el) => {
      const canvas = el as HTMLCanvasElement;
      const { data } = canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height);
      let sum = 0;
      for (let i = 3; i < data.length; i += 4) sum += data[i];
      return sum;
    });
  await expect.poll(frame).toBeGreaterThan(0);
  for (const block of ["#features", "footer"]) {
    await page.locator(block).scrollIntoViewIfNeeded();
    expect(await field.boundingBox()).toEqual({ x: 0, y: 0, ...page.viewportSize() });
    const before = await frame();
    await expect.poll(frame).not.toBe(before);
  }
});

test("the feature illustrations are drawn, and hidden from assistive technology", async ({ page }) => {
  await page.goto("/");
  const figures = page.locator('#features div[aria-hidden="true"][style*="aspect-ratio"]');
  await expect(figures).toHaveCount(3);
  await figures.first().scrollIntoViewIfNeeded();
  await expect(figures.first().locator("svg path").first()).toBeAttached();
});

test("scroll-linked sections follow the scroll in both directions", async ({ page }) => {
  await page.goto("/");
  // Puts the top of `selector` at `fraction` of the viewport height.
  const place = (selector: string, fraction: number) =>
    page.evaluate(
      ([s, f]) => {
        const top = document.querySelector(s as string)!.getBoundingClientRect().top + window.scrollY;
        window.scrollTo(0, top - window.innerHeight * (f as number));
      },
      [selector, fraction],
    );
  const number = (selector: string, read: (el: Element) => number) => () => page.locator(selector).first().evaluate(read);

  // A card: not started below the screen, in place once it is well inside, and back again.
  const cardOpacity = number("#features [data-reveal]", (el) => Number(getComputedStyle(el).opacity));
  for (const [fraction, expected] of [[1.1, 0], [0.4, 1], [1.1, 0], [0.4, 1]]) {
    await place("#features .grid", fraction);
    await expect.poll(cardOpacity).toBe(expected);
  }

  // A title: the words come up in reading order and dim again on the way back.
  const title = page.getByRole("heading", { name: "Every flag can be traced" });
  const words = () => title.evaluate((h) => [...h.querySelectorAll("[data-word]")].map((w) => Number(getComputedStyle(w).opacity)));
  // The browser prefers the light theme here, where a word starts at 50%.
  await place("#features-title", 0.7);
  await expect.poll(async () => (await words()).at(-1)).toBe(0.5);
  expect((await words())[0]).toBe(1);
  await place("#features-title", 0.3);
  await expect.poll(async () => Math.min(...(await words()))).toBe(1);
  await place("#features-title", 1.05);
  await expect.poll(async () => Math.max(...(await words()))).toBe(0.5);

  // The pipeline: nodes light one after another going down and go out again going up.
  const pipeline = "#features div:has(> ol.grid)";
  const lit = () =>
    page.locator(`${pipeline} > ol > li > span[aria-hidden]`).evaluateAll((nodes) => nodes.filter((n) => Number(getComputedStyle(n).opacity) === 1).length);
  await place(pipeline, 0.95);
  await expect.poll(lit).toBe(0);
  await place(pipeline, 0.55);
  await expect.poll(lit).toBeGreaterThan(0);
  expect(await lit()).toBeLessThan(5);
  await place(pipeline, 0.2);
  await expect.poll(lit).toBe(5);
  await place(pipeline, 0.95);
  await expect.poll(lit).toBe(0);
});

test("in the dark theme a title starts dimmer, as far as its contrast allows", async ({ browser }) => {
  const context = await browser.newContext({ colorScheme: "dark" });
  const page = await context.newPage();
  await page.goto("/");
  const title = page.getByRole("heading", { name: "Every flag can be traced" });
  await title.evaluate((h) => window.scrollTo(0, h.getBoundingClientRect().top + window.scrollY - window.innerHeight * 1.05));
  const brightest = () => title.evaluate((h) => Math.max(...[...h.querySelectorAll("[data-word]")].map((w) => Number(getComputedStyle(w).opacity))));
  await expect.poll(brightest).toBe(0.4);
  await context.close();
});

// Records the theme <html> has when <body> starts, which is before anything is painted.
function recordThemeAtBody() {
  new MutationObserver((_, observer) => {
    if (!document.body) return;
    observer.disconnect();
    (window as unknown as { themeAtBody: string }).themeAtBody = document.documentElement.classList.contains("dark") ? "dark" : "light";
  }).observe(document, { childList: true, subtree: true });
}
const themeAtBody = (page: Page) => page.evaluate(() => (window as unknown as { themeAtBody?: string }).themeAtBody);

for (const scheme of ["light", "dark"] as const) {
  test(`a first visit follows the OS's ${scheme} preference from the first paint`, async ({ browser }) => {
    const context = await browser.newContext({ colorScheme: scheme });
    const page = await context.newPage();
    await page.addInitScript(recordThemeAtBody);
    await page.goto("/");
    expect(await themeAtBody(page)).toBe(scheme);
    await expect(page.locator("html")).toHaveAttribute("data-theme-pref", "system");
    const background = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    expect(background).toBe(scheme === "dark" ? "rgb(12, 11, 10)" : "rgb(250, 248, 245)");
    await context.close();
  });
}

test("the theme menu switches at once, keeps the choice across a reload, and hydrates cleanly", async ({ page }) => {
  // The script that sets the theme comes before <body>, so no page is painted in the other theme.
  const markup = await (await page.request.get("/check")).text();
  expect(markup.indexOf("lablint.theme")).toBeGreaterThan(0);
  expect(markup.indexOf("lablint.theme")).toBeLessThan(markup.indexOf("<body"));

  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.addInitScript(recordThemeAtBody);
  await page.goto("/check");
  const html = page.locator("html");
  const menu = page.getByRole("button", { name: "Color theme" });
  await expect(html).not.toHaveClass(/\bdark\b/);
  await expect(menu.locator('[data-theme-icon="system"]')).toBeVisible();

  await menu.click();
  await expect(page.getByRole("menuitemradio", { name: "System (light)" })).toHaveAttribute("aria-checked", "true");
  await page.getByRole("menuitemradio", { name: "Dark" }).click();
  await expect(html).toHaveClass(/\bdark\b/);
  await expect(page.getByRole("menuitemradio")).toHaveCount(0);

  await page.reload();
  expect(await themeAtBody(page)).toBe("dark");
  await expect(html).toHaveAttribute("data-theme-pref", "dark");
  await expect(menu.locator('[data-theme-icon="dark"]')).toBeVisible();
  await expect(menu.locator('[data-theme-icon="system"]')).toBeHidden();

  // From the keyboard: arrows move through the choices, Escape closes and gives focus back.
  await menu.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("menu")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("menu")).toBeHidden();
  await expect(menu).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("menuitemradio", { name: /^System/ })).toBeFocused();
  await page.keyboard.press("ArrowDown");
  const light = page.getByRole("menuitemradio", { name: "Light" });
  await expect(light).toBeFocused();
  // Keyboard focus is visible (WCAG 2.4.7): the ring, not only a faint highlight.
  expect(await light.evaluate((el) => getComputedStyle(el).outlineStyle)).toBe("solid");
  await page.keyboard.press("Enter");
  await expect(html).toHaveAttribute("data-theme-pref", "light");
  await expect(html).not.toHaveClass(/\bdark\b/);

  // System follows the OS, also when it changes while the page is open.
  await menu.click();
  await page.getByRole("menuitemradio", { name: /^System/ }).click();
  await expect(html).toHaveAttribute("data-theme-pref", "system");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(html).toHaveClass(/\bdark\b/);
  expect(errors).toEqual([]);
});

test("the hero stays usable while it scrolls away, and comes back", async ({ page }) => {
  await page.goto("/");
  const copy = page.locator("[data-hero='copy']");
  const opacity = () => copy.evaluate((el) => Number(getComputedStyle(el).opacity));
  await page.evaluate(() => window.scrollTo(0, 320));
  await expect.poll(opacity).toBeLessThan(0.9);
  const preset = page.getByRole("button", { name: "Inspect a flag" });
  await preset.click();
  await expect(preset).toHaveAttribute("aria-pressed", "true");
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect.poll(opacity).toBe(1);
});

test("a link to a section lands on it, although the pinned workflow adds its length late", async ({ page }) => {
  await page.goto("/#features");
  const top = () => page.locator("#features").evaluate((el) => Math.round(el.getBoundingClientRect().top));
  // Under the fixed header, where the scroll padding puts it, and it stays there.
  await expect.poll(top).toBe(88);
  await page.waitForTimeout(1000);
  expect(await top()).toBe(88);
  await expect(page.getByRole("heading", { name: "Every flag can be traced" })).toBeInViewport();
});

test("reduced motion shows every section at rest", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  await page.goto("/");
  // Long enough for the scroll library to have loaded, had anything asked for it.
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight / 2));
  await page.waitForTimeout(800);
  const state = await page.evaluate(() => {
    const styles = (selector: string) => [...document.querySelectorAll(selector)].map((el) => getComputedStyle(el));
    return {
      pins: document.querySelectorAll(".pin-spacer").length,
      dimWords: styles("h2 [data-word]").filter((s) => s.opacity !== "1").length,
      hidden: styles("[data-reveal]").filter((s) => s.opacity !== "1").length,
      moved: styles("[data-reveal]").filter((s) => s.transform !== "none").length,
      clipped: styles("footer [data-reveal]").filter((s) => s.clipPath !== "none").length,
      titles: [...document.querySelectorAll("h2[aria-label]")].length,
    };
  });
  expect(state).toEqual({ pins: 0, dimWords: 0, hidden: 0, moved: 0, clipped: 0, titles: 5 });
  await expect(page.getByRole("heading", { name: "What LabLint is made of" })).toBeVisible();
  await context.close();
});

// 390 px, and 360 px, the most common Android width.
for (const device of ["iPhone 13", "Galaxy S8"]) {
  test(`no page scrolls sideways on a phone (${device})`, async ({ browser }) => {
    const context = await browser.newContext({ ...devices[device] });
    const page = await context.newPage();
    for (const path of ["/", "/check", "/runs/example-pendulum", "/batches/demo", "/runs/demo-batch-bandul-01"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, path).toBeLessThanOrEqual(0);
      // The header still has room for the theme menu.
      const menu = await page.getByRole("button", { name: "Color theme" }).boundingBox();
      expect(menu && menu.x >= 0 && menu.x + menu.width <= page.viewportSize()!.width, path).toBe(true);
    }
    await context.close();
  });
}

test("a long result fits the list of matches on a phone", async ({ browser }) => {
  const context = await browser.newContext({ ...devices["Galaxy S8"] });
  const page = await context.newPage();
  await page.goto("/runs/example-pendulum");
  await page.getByText(/ other results match$/).click();
  const table = page.getByRole("table").filter({ has: page.getByRole("columnheader", { name: "Recomputed" }) });
  // The example has short results only, so one of its rows gets the text of a chemistry report.
  const past = await table.evaluate((t: HTMLTableElement) => {
    const [name, report, recomputed] = t.rows[1].cells;
    name.firstElementChild!.textContent = "Concentration_stock (mean)";
    report.textContent = "3.614 × 10⁻⁶ mol dm⁻³";
    recomputed.textContent = "≈ 3.61298 × 10⁻⁶";
    return t.getBoundingClientRect().right - t.closest("details")!.getBoundingClientRect().right;
  });
  expect(past).toBeLessThanOrEqual(0);
  await context.close();
});

test("no page scrolls sideways on desktop and tablet viewports", async ({ page }) => {
  for (const viewport of [
    { width: 1280, height: 800 },
    { width: 768, height: 1024 },
  ]) {
    await page.setViewportSize(viewport);
    for (const path of ["/", "/check", "/runs/example-pendulum", "/batches/demo"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, `${path} @ ${viewport.width}x${viewport.height}`).toBeLessThanOrEqual(0);
    }
  }
});
