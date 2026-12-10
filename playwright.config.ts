import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

const backendURL = "http://127.0.0.1:8432";
const appURL = "http://127.0.0.1:3432";

export default defineConfig({
  testDir: "./tests/browser",
  testMatch: "*.spec.ts",
  timeout: 90_000,
  use: {
    ...devices["Desktop Chrome"],
    baseURL: appURL,
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "cd backend && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8432",
      url: `${backendURL}/health`,
      env: {
        APP_ENV: "test",
        ENABLE_DEMO_DATA: "true",
        DATA_DIR: mkdtempSync(join(tmpdir(), "lostiee-browser-")),
        DATABASE_URL: "",
        GEMINI_API_KEY: "",
        R2_ACCOUNT_ID: "",
        CLOUDFLARE_ACCOUNT_ID: "",
      },
    },
    {
      command: "npm run dev -- --hostname 127.0.0.1 --port 3432",
      url: appURL,
      env: { INTERNAL_BACKEND_URL: backendURL, NEXT_PUBLIC_API_URL: "" },
    },
  ],
});
