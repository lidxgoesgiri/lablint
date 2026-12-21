import { expect, test } from "@playwright/test";

test("pages send the security headers, and nothing on them breaks the content security policy", async ({ page }) => {
  const violations: string[] = [];
  page.on("console", (message) => {
    if (/Content Security Policy/i.test(message.text())) violations.push(message.text());
  });
  for (const path of ["/", "/check", "/runs/example-pendulum", "/batches/demo"]) {
    const headers = (await page.goto(path))!.headers();
    expect(headers["content-security-policy"], path).toContain("frame-ancestors 'none'");
    expect(headers["x-content-type-options"], path).toBe("nosniff");
    expect(headers["x-frame-options"], path).toBe("DENY");
    // The page hydrates: the theme menu opens.
    await page.getByRole("button", { name: "Color theme" }).click();
    await expect(page.getByRole("menu"), path).toBeVisible();
    await page.keyboard.press("Escape");
  }
  expect(violations).toEqual([]);
});
