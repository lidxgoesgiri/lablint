import { expect, test } from "@playwright/test";

test("landing page leads to the upload page", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Every number in");
  await page.getByRole("button", { name: "Show the math" }).click();
  await expect(page.getByText("reported →")).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Check a report" }).click();
  await expect(page).toHaveURL(/\/check$/);
});

test("reduced motion keeps every section readable", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  await page.goto("/");
  for (const name of ["How it works", "Features"]) {
    await page.getByRole("link", { name }).click();
  }
  await expect(page.getByRole("heading", { name: "The AI reads. The engine decides." })).toBeVisible();
  await expect(page.getByText("Explain", { exact: true }).first()).toBeVisible();
  await context.close();
});
