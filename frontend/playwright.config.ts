import fs from "node:fs";
import { defineConfig } from "@playwright/test";

const systemChromePaths = [
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
];

const detectedExecutable = systemChromePaths.find((p) => fs.existsSync(p));

export default defineConfig({
  testDir: "./e2e",
  timeout: 180_000,
  expect: {
    timeout: 60_000,
  },
  reporter: [["list"]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:5173",
    headless: true,
    launchOptions: detectedExecutable ? { executablePath: detectedExecutable } : undefined,
  },
});
