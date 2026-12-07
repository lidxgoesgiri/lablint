import { expect, test } from "@playwright/test";

// Runs against the typed fake of the runs API, which serves engine fixtures. The same flow on the
// real API is in live/student-flow.spec.ts.
test("upload, confirm and read the results", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/check");

  const submit = page.getByRole("button", { name: "Check my report" });
  await page.getByLabel("Lab report").setInputFiles({
    name: "bandul.docx",
    mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    buffer: Buffer.from("synthetic"),
  });
  await page.getByRole("radio", { name: "Simple pendulum" }).check();
  // The recommended model is picked already; another one is a click away.
  await expect(page.getByRole("radio", { name: "deepseek-v4-flash Recommended" })).toBeChecked();
  await page.getByRole("radio", { name: "ernie-5.5-flash-preview" }).check();

  // Without consent nothing is uploaded (FR-UP-6): the form explains and moves focus to the checkbox.
  const consent = page.getByLabel("I understand, and my upload contains no personal data.");
  await submit.click();
  await expect(page.getByRole("alert").filter({ hasText: "no personal data" })).toBeVisible();
  await expect(consent).toBeFocused();
  await expect(page).toHaveURL(/\/check$/);

  await consent.check();
  await submit.click();

  await expect(page).toHaveURL(/\/runs\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 15_000 });

  // Two-way highlighting: item to report and back.
  await page.getByRole("button", { name: /^g \(value\) = 9\.35/ }).click();
  await expect(page.getByRole("button", { name: /^Claim g \(value\)/ })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: "Looks right, check the numbers" }).click();
  await expect(page.getByRole("status")).toHaveText("3 issues found", { timeout: 15_000 });

  const b01 = page.getByRole("article", { name: /^B-01/ });
  await b01.getByRole("button", { name: "Explain" }).click();
  await expect(b01.getByText("Power factor dropped", { exact: true })).toBeVisible();
  await b01.getByRole("button", { name: "Copy trace" }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("Fingerprint: M-01");
  await b01.getByRole("button", { name: "Show in report" }).click();
  await expect(page.getByRole("article", { name: /^Report/ }).getByRole("button", { name: /^Error B-01/ })).toBeFocused();
});

test("the upload form is ready for the next report after an upload", async ({ page }) => {
  await page.goto("/check");
  await page.getByLabel("Lab report").setInputFiles({
    name: "bandul.docx",
    mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    buffer: Buffer.from("synthetic"),
  });
  await page.getByRole("radio", { name: "Simple pendulum" }).check();
  await page.getByRole("checkbox", { name: "I understand, and my upload contains no personal data." }).check();
  await page.getByRole("button", { name: "Check my report" }).click();
  await expect(page).toHaveURL(/\/runs\/[0-9a-f-]{36}$/);

  // Next keeps /check mounted behind the run page, so this is the form that was sent, not a new one.
  await page.getByRole("navigation", { name: "App" }).getByRole("link", { name: "Check a report" }).click();
  await expect(page).toHaveURL(/\/check$/);
  await expect(page.getByRole("button", { name: "Check my report" })).toBeEnabled();
  await expect(page.getByRole("progressbar")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Remove bandul.docx" })).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: "I understand, and my upload contains no personal data." })).not.toBeChecked();
  await expect(page.getByRole("radio", { name: "Simple pendulum" })).toBeChecked();
});

test("the confirmation and results screens work with the keyboard only", async ({ page }) => {
  await page.goto("/runs/example-pendulum");
  await expect(page.getByRole("status")).toHaveText("3 issues found");
  const toggle = page.getByRole("button", { name: /^Error A-01 Descriptive statistics/ }).first();
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("article", { name: /^A-01/ }).getByText("Population and sample SD swapped", { exact: true })).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toBeVisible();
});

test("the status pill stays beside the title on a tablet when the results arrive", async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  await page.goto("/runs/example-pendulum");
  await expect(page.getByRole("status")).toHaveText("3 issues found");

  // Wrapped under the longer text of the results, the pill pushed the whole report down a row.
  const title = (await page.getByRole("heading", { level: 1, name: "Results" }).boundingBox())!;
  await expect.poll(async () => (await page.getByRole("status").boundingBox())!.y).toBeLessThan(title.y + title.height);
});
