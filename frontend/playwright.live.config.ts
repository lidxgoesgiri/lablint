import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

// The student flow against the real backend: `pnpm test:e2e:live`.
//
// It starts three things: a stand-in for the LLM provider (no real model is ever called), the API
// from ../backend with that stand-in as its provider, and a production build of this app wired to
// that API. It needs uv and a PostgreSQL the API may write to: by default the one from
// `docker compose -f infra/docker-compose.yml up postgres`, or set E2E_DATABASE_URL.
const LLM = "http://127.0.0.1:8099";
const API = "http://127.0.0.1:8001";
const WEB = "http://localhost:3101";

const reuseExistingServer = !process.env.CI;
const secret = () => randomBytes(24).toString("hex");

export default defineConfig({
  testDir: "tests/e2e/live",
  // One run at a time: the API keeps its rate limits and its LLM quota per process.
  workers: 1,
  use: { baseURL: WEB },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    { command: "node tests/e2e/live/fake-llm.mjs 8099", url: LLM, reuseExistingServer },
    {
      command: "uv run alembic upgrade head && uv run uvicorn lablint.main:app --host 127.0.0.1 --port 8001",
      cwd: "../backend",
      url: `${API}/api/v1/ready`,
      timeout: 120_000,
      reuseExistingServer,
      env: {
        DATABASE_URL: process.env.E2E_DATABASE_URL ?? "postgresql+psycopg://lablint:lablint@localhost:5432/lablint",
        LLM_BASE_URL: `${LLM}/v1`,
        LLM_API_KEY: "not-a-real-key",
        LLM_MODELS: "fixture/model",
        // A second provider, here the same stand-in, so the suite can pick a model that is not
        // the recommended one.
        LLM2_BASE_URL: `${LLM}/v1`,
        LLM2_API_KEY: "not-a-real-key",
        LLM2_MODELS: "fixture/second",
        // Enough for the reports the suite has read (four calls at most), few enough for its last
        // test to run out of.
        LLM_DAILY_QUOTA: "5",
        LLM2_DAILY_QUOTA: "5",
        UPLOAD_TOKEN_SECRET: secret(),
        SESSION_SECRET: secret(),
        STORAGE_DIR: path.join(tmpdir(), "lablint-e2e-uploads"),
        // The browser PUTs files straight to the API, which only allows this origin.
        FRONTEND_ORIGIN: WEB,
      },
    },
    {
      command: "pnpm build && pnpm start -p 3101",
      url: WEB,
      timeout: 300_000,
      reuseExistingServer,
      env: { API_ORIGIN: API, NEXT_PUBLIC_API_ORIGIN: API, NEXT_PUBLIC_API_MOCK: "false" },
    },
  ],
});
