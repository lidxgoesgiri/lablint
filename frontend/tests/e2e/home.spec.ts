import { devices, expect, test } from "@playwright/test";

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
  await expect(page.getByRole("heading", { name: "The AI reads. The engine decides." })).toBeVisible();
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
  // Nothing loops, so there is nothing to pause and no WebGL background.
  await expect(page.getByRole("button", { name: "Pause motion" })).toHaveCount(0);
  await expect(page.locator("canvas.vanta-canvas")).toHaveCount(0);
  await context.close();
});

test("ambient motion can be paused and resumed from the features section", async ({ page }) => {
  await page.goto("/");
  const features = page.locator("#features");
  await features.getByRole("button", { name: "Pause motion" }).click();
  await expect(features.getByRole("button", { name: "Play motion" })).toBeVisible();
  // The illustrations are decoration: drawn, but hidden from assistive technology.
  const figures = features.locator('div[aria-hidden="true"][style*="aspect-ratio"]');
  await expect(figures).toHaveCount(3);
  await figures.first().scrollIntoViewIfNeeded();
  await expect(figures.first().locator("svg path").first()).toBeAttached();
  await features.getByRole("button", { name: "Play motion" }).click();
  await expect(features.getByRole("button", { name: "Pause motion" })).toBeVisible();
});

test("no page scrolls sideways on a phone", async ({ browser }) => {
  const context = await browser.newContext({ ...devices["iPhone 13"] });
  const page = await context.newPage();
  for (const path of ["/", "/check", "/runs/example-pendulum"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
  await context.close();
});
