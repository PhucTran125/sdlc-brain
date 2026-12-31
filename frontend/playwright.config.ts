import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:3000", launchOptions: { executablePath: process.env.CHROMIUM_PATH } },
  projects: [
    { name: "setup", testMatch: "login.setup.ts" },
    { name: "app", testMatch: "*.spec.ts", dependencies: ["setup"] },
  ],
  webServer: [
    { command: "./e2e/backend.sh", url: "http://127.0.0.1:8000/readyz", timeout: 120_000, reuseExistingServer: false },
    {
      command: "API_URL=http://127.0.0.1:8000 npm run start -- --hostname 127.0.0.1 --port 3000",
      url: "http://127.0.0.1:3000",
      timeout: 60_000,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
