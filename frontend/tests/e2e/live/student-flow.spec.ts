import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

// Runs against the real API (see playwright.live.config.ts). The files are the synthetic showcase
// reports; what the page shows is what the backend read and computed from them.
const DEMO = path.resolve(process.cwd(), "../samples/synthetic/demo");

async function submit(page: Page, file: string, lab: string) {
  await page.goto("/check");
  await page.getByLabel("Lab report").setInputFiles(path.join(DEMO, file));
  await page.getByRole("radio", { name: lab }).check();
  await page.getByLabel("I understand, and my upload contains no personal data.").check();
  await page.getByRole("button", { name: "Check my report" }).click();
  await expect(page).toHaveURL(/\/runs\/[0-9a-f-]{36}$/);
}

test("a report goes through upload, confirmation and results on the real API", async ({ page }) => {
  await page.goto("/check");
  await expect(page.getByText("Demo mode.")).toHaveCount(0);

  await submit(page, "demo-bandul.docx", "Simple pendulum");
  await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 30_000 });

  // An extracted claim, and the line of the uploaded report it was read from.
  await page.getByRole("button", { name: /^g \(value\) = 9\.35/ }).click();
  await expect(page.getByRole("button", { name: /^Claim g \(value\)/ })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: "Looks right, check the numbers" }).click();
  await expect(page.getByRole("status")).toHaveText(/issues found$/, { timeout: 30_000 });
  // Two of the planted mistakes show with what was read. The third needs the edit in the next test.
  const a01 = page.getByRole("article", { name: /^A-01/ });
  await a01.getByRole("button", { name: "Explain" }).click();
  await expect(a01.getByText("Population and sample SD swapped", { exact: true })).toBeVisible();
  await expect(page.getByRole("article", { name: /^G-01/ })).toBeVisible();

  // The run lives on the server, so the link still works in a fresh tab.
  await page.reload();
  await expect(page.getByRole("status")).toHaveText(/issues found$/);
  await expect(page.getByRole("article", { name: /^A-01/ })).toBeVisible();
});

test("a value corrected during confirmation is what the engine checks", async ({ page }) => {
  await submit(page, "demo-bandul.docx", "Simple pendulum");
  await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 30_000 });

  // The report states the period's uncertainty only as a result, so the data column comes back
  // without one. Filling it in lets the engine check how the uncertainty of g was propagated.
  await page.getByRole("button", { name: "Edit T: 8 values in s" }).click();
  const editor = page.getByRole("form", { name: "Edit item" });
  await editor.getByLabel("Uncertainty").fill("0.004");
  await editor.getByRole("button", { name: "Save" }).click();

  await page.getByRole("button", { name: "Looks right, check the numbers" }).click();
  await expect(page.getByRole("status")).toHaveText("3 issues found", { timeout: 30_000 });
  const b01 = page.getByRole("article", { name: /^B-01/ });
  await b01.getByRole("button", { name: "Explain" }).click();
  await expect(b01.getByText("Power factor dropped", { exact: true })).toBeVisible();
});

test("when extraction fails, the claims can be entered by hand and checked", async ({ page }) => {
  // The stand-in provider has no answer for this report, so the API reports a failed extraction
  // and leaves the run open for manual entry (PRD 8.4).
  await submit(page, "demo-ohm.docx", "Ohm's law");
  await expect(page.getByRole("alert").filter({ hasText: "enter the claims by hand" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("status")).toHaveText("Extraction failed");
  // The report was still read: its text is on the page.
  await expect(page.getByRole("article", { name: /^Report/ })).toContainText("ohm");

  await page.getByLabel("Missing something?").selectOption({ label: "Quantity" });
  await page.getByRole("button", { name: "Add item" }).click();
  const editor = page.getByRole("form", { name: "Edit item" });
  await editor.getByLabel("Name", { exact: true }).fill("R_ref");
  await editor.getByLabel("Value (optional)", { exact: true }).fill("220");
  await editor.getByRole("button", { name: "Save" }).click();

  await page.getByRole("button", { name: "Looks right, check the numbers" }).click();
  // A constant on its own gives the engine nothing to disagree with.
  await expect(page.getByRole("status")).toHaveText("All numbers check out", { timeout: 30_000 });
});

test("the example run needs no API", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (request) => request.url().includes("/api/") && calls.push(request.url()));
  await page.goto("/runs/example-pendulum");
  await expect(page.getByRole("status")).toHaveText("3 issues found");
  expect(calls).toEqual([]);
});

test("a file the API cannot read ends as a failed check with a way back", async ({ page }) => {
  await page.goto("/check");
  // Not a DOCX inside, although the name says so: ingestion rejects it after the upload.
  await page.getByLabel("Lab report").setInputFiles({
    name: "not-a-report.docx",
    mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    buffer: Buffer.from("this is not a zip archive"),
  });
  await page.getByRole("radio", { name: "Simple pendulum" }).check();
  await page.getByLabel("I understand, and my upload contains no personal data.").check();
  await page.getByRole("button", { name: "Check my report" }).click();
  await expect(page.getByRole("status")).toHaveText("Failed", { timeout: 30_000 });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("The check failed");
  await expect(page.getByText("not-a-report.docx: The file is not a valid DOCX")).toBeVisible();
  await expect(page.getByRole("link", { name: "Upload again" })).toBeVisible();
});
