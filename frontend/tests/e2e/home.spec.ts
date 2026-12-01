import { expect, test } from "@playwright/test";

test("home page shows the API health status", async ({ page }) => {
  await page.route("**/api/v1/health", (route) => route.fulfill({ json: { status: "ok" } }));
  await page.goto("/");
  await expect(page.getByRole("status")).toHaveText("API: ok");
});
