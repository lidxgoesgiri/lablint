import path from "node:path";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// Runs against the real API (see playwright.live.config.ts). The files are the synthetic showcase
// reports; what the page shows is what the backend read and computed from them.
const DEMO = path.resolve(process.cwd(), "../samples/synthetic/demo");

/** Completions the stand-in provider has been asked for so far. */
const asked = async (request: APIRequestContext) =>
  ((await (await request.get("http://127.0.0.1:8099")).json()) as { calls: number }).calls;

async function submit(page: Page, file: string, lab: string, model?: string) {
  await page.goto("/check");
  await page.getByLabel("Lab report").setInputFiles(path.join(DEMO, file));
  await page.getByRole("radio", { name: lab }).check();
  if (model) await page.getByRole("radio", { name: model, exact: true }).check();
  await page.getByLabel("I understand, and my upload contains no personal data.").check();
  await page.getByRole("button", { name: "Check my report" }).click();
  await expect(page).toHaveURL(/\/runs\/[0-9a-f-]{36}$/);
}

/** Enters readings and their mean by hand: the least the engine can compare. */
async function addReadings(page: Page) {
  const editor = page.getByRole("form", { name: "Edit item" });
  await page.getByLabel("Missing something?").selectOption({ label: "Quantity" });
  await page.getByRole("button", { name: "Add item" }).click();
  await editor.getByLabel("Name", { exact: true }).fill("R");
  await editor.getByLabel("Kind").selectOption({ label: "data column" });
  await editor.getByLabel("Values", { exact: true }).fill("219; 220; 221");
  await editor.getByRole("button", { name: "Save" }).click();

  await page.getByLabel("Missing something?").selectOption({ label: "Claim" });
  await page.getByRole("button", { name: "Add item" }).click();
  await editor.getByLabel("Quantity", { exact: true }).fill("R");
  await editor.getByLabel("Statistic").selectOption({ label: "mean" });
  await editor.getByLabel("Value", { exact: true }).fill("220");
  await editor.getByRole("button", { name: "Save" }).click();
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

  await addReadings(page);
  await page.getByRole("button", { name: "Looks right, check the numbers" }).click();
  await expect(page.getByRole("status")).toHaveText("No mistakes found", { timeout: 30_000 });
});

test("a report is read by the model that was picked", async ({ page, request }) => {
  await page.goto("/check");
  // Models are named after themselves, not after who hosts them, and the first is recommended.
  await expect(page.getByRole("radio", { name: "model Recommended" })).toBeChecked();

  await submit(page, "demo-bandul.docx", "Simple pendulum", "second");
  await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 30_000 });
  const run = await (await request.get(`http://127.0.0.1:8001/api/v1/runs/${page.url().split("/").pop()}`)).json();
  expect(run.extractor_model).toBe("fixture/second");
});

test("uploading the same report again costs no new model call", async ({ page, request }) => {
  await submit(page, "demo-bandul.docx", "Simple pendulum");
  await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 30_000 });
  const first = page.url();
  const before = await asked(request);

  await submit(page, "demo-bandul.docx", "Simple pendulum");
  await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 30_000 });
  // A run of its own, with the same items read, and the provider was not asked for them again.
  expect(page.url()).not.toBe(first);
  await expect(page.getByRole("button", { name: /^g \(value\) = 9\.35/ })).toBeVisible();
  expect(await asked(request)).toBe(before);
});

test("the example on the landing page needs neither the API nor a model", async ({ page, request }) => {
  const before = await asked(request);
  const calls: string[] = [];
  page.on("request", (sent) => sent.url().includes("/api/") && calls.push(sent.url()));

  await page.goto("/");
  await page.getByRole("link", { name: "See an example" }).click();
  await expect(page).toHaveURL(/\/runs\/example-pendulum$/);
  await expect(page.getByRole("status")).toHaveText("3 issues found");
  // A full result: the flag opens with its explanation.
  const a01 = page.getByRole("article", { name: /^A-01/ });
  await a01.getByRole("button", { name: "Explain" }).click();
  await expect(a01.getByText("Population and sample SD swapped", { exact: true })).toBeVisible();

  // The landing page wakes a sleeping API, then asks for the labs and the models. The example asks for nothing.
  expect(calls.filter((url) => !/\/api\/v1\/(health|labs|models)$/.test(url))).toEqual([]);
  expect(await asked(request)).toBe(before);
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

// Keep this test last: it spends what is left of the day's quota of the API under test.
test("when the day's quota is spent, the page says so calmly and stays useful", async ({ page }) => {
  const title = page.getByRole("heading", { level: 1 });

  await test.step("the quota runs out", async () => {
    // A failed extraction is never cached, so each upload of this report spends one of the five
    // calls a day the API under test may make to each provider (playwright.live.config.ts).
    for (let upload = 0; upload < 4; upload++) {
      await submit(page, "demo-ohm.docx", "Ohm's law");
      await expect(title).toHaveText(/quota is used up|by hand/, { timeout: 30_000 });
      if ((await title.textContent())?.includes("quota")) break;
    }
    await expect(title).toHaveText("Today's AI quota is used up");
    await expect(page.getByRole("status")).toHaveText("Daily limit reached");
    // A notice, not an error: the API's message is not announced as an alert.
    await expect(page.getByRole("alert").filter({ hasText: "quota" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Open the example report" })).toHaveAttribute("href", "/runs/example-pendulum");
  });

  await test.step("numbers entered by hand are still checked", async () => {
    await addReadings(page);
    await page.getByRole("button", { name: "Looks right, check the numbers" }).click();
    await expect(page.getByRole("status")).toHaveText("No mistakes found", { timeout: 30_000 });
  });

  await test.step("a report read before still opens, from the cache", async () => {
    await submit(page, "demo-bandul.docx", "Simple pendulum");
    await expect(page.getByRole("status")).toHaveText("Needs review", { timeout: 30_000 });
  });
});
