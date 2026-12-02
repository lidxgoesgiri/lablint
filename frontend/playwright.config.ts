import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  // The specs in live/ need the real backend: see playwright.live.config.ts.
  testIgnore: "**/live/**",
  use: { baseURL: "http://localhost:3000" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "pnpm dev",
    url: "http://localhost:3000",
    reuseExistingServer: !process.env.CI,
    // The app pages run on the typed fake here, whatever API_ORIGIN the shell has.
    env: { NEXT_PUBLIC_API_MOCK: "true" },
  },
});
