import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests/browser",
  workers: 1,
  use: {
    channel:
      process.env.PW_CHANNEL === "chromium"
        ? undefined
        : process.env.PW_CHANNEL || "chrome",
    headless: true,
    launchOptions: {
      args: [
        "--use-fake-device-for-media-stream",
        "--use-fake-ui-for-media-stream",
      ],
    },
  },
  projects: [
    {
      name: "mock-observations",
      testMatch: "import-assessment.spec.ts",
      use: { baseURL: "http://127.0.0.1:5175" },
    },
    {
      name: "api-compatibility",
      testMatch: ["v3-compatibility.spec.ts", "camera.spec.ts", "lab.spec.ts"],
      use: { baseURL: "http://127.0.0.1:5176" },
    },
    {
      name: "production-pwa",
      testMatch: "pwa.spec.ts",
      use: { baseURL: "http://127.0.0.1:5177" },
    },
  ],
  webServer: [
    {
      command: "npm run dev:mock -- --port 5175",
      url: "http://127.0.0.1:5175",
      reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --port 5176",
      url: "http://127.0.0.1:5176",
      reuseExistingServer: false,
    },
    {
      command: "npm run build && npm run preview -- --port 5177",
      url: "http://127.0.0.1:5177",
      reuseExistingServer: false,
    },
  ],
});
