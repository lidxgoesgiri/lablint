import { devices, expect, test } from "@playwright/test";

// The class dashboard of the seeded demo batch (ADR-14). It ships with the app as engine output,
// so nothing here waits for an API.
for (const [name, options] of [
  ["a desktop", { viewport: { width: 1440, height: 900 } }],
  ["a phone", devices["iPhone 13"]],
  ["a phone with reduced motion", { ...devices["iPhone 13"], reducedMotion: "reduce" }],
] as const) {
  test(`the class dashboard shows the batch on ${name} and opens a report`, async ({ browser }) => {
    const context = await browser.newContext(options);
    const page = await context.newPage();
    await page.goto("/batches/demo");

    await expect(page.getByRole("heading", { level: 1, name: "Class dashboard" })).toBeVisible();
    await expect(page.getByRole("note")).toContainText("These 20 reports are synthetic");
    await expect(page.getByRole("table", { name: "Reports" }).getByRole("rowheader")).toHaveCount(20);
    const common = page.getByRole("list", { name: "Mistakes behind the numbers" }).getByRole("listitem").first();
    await expect(common).toContainText("Half range used as uncertainty");
    await expect(common).toContainText("5 of 20 reports");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);

    // An example report of the most common mistake opens its own result view.
    await common.getByRole("link", { name: "bandul-03" }).click();
    await expect(page).toHaveURL(/\/runs\/demo-batch-bandul-03$/);
    await expect(page.getByRole("status")).toHaveText("3 issues found");
    await expect(page.getByText("bandul-03.docx", { exact: true })).toBeVisible();
    await context.close();
  });
}

test("the CSV export downloads one row of feedback per report", async ({ page }) => {
  await page.goto("/batches/demo");
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Export CSV" }).click()]);

  expect(download.suggestedFilename()).toBe("lablint-demo-batch.csv");
  const response = await page.request.get("/batches/demo/export.csv");
  expect(response.headers()["content-type"]).toContain("text/csv");
  const rows = (await response.text()).trimEnd().split("\n");
  expect(rows[0]).toContain("report,errors,warnings,info,checks,feedback");
  expect(rows).toHaveLength(21);
});
