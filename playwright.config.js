const { defineConfig } = require("@playwright/test");

module.exports = defineConfig({
  testDir: "./tests",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:8001",
    viewport: { width: 1280, height: 800 },
    trace: "retain-on-failure",
  },
  webServer: {
    command: "py -3 -m uvicorn app.main:app --port 8001",
    url: "http://127.0.0.1:8001/api/health",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
