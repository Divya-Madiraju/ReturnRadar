import { expect, test } from "@playwright/test";

const ALL_APP_ROUTES: string[] = [
  "/",
  "/returns",
  "/return-analytics",
  "/products",
  "/customers",
  "/suppliers",
  "/financials",
  "/forecasting",
  "/risk-prediction",
  "/anomalies",
  "/root-causes",
  "/recommendations",
  "/inspections",
  "/logistics",
  "/feedback",
  "/policies",
  "/reports",
  "/notifications",
  "/users",
  "/settings",
];

test("authenticates against live backend and traverses all 20 SaaS workspace routes cleanly", async ({
  page,
}) => {
  const pageErrors: string[] = [];
  const apiErrors: string[] = [];

  page.on("pageerror", (err) => pageErrors.push(err.message));
  page.on("response", (resp) => {
    if (resp.url().includes("/api/") && resp.status() >= 400) {
      apiErrors.push(`${resp.status()} ${resp.url()}`);
    }
  });

  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Sign in to ReturnRadar" })).toBeVisible();
  await page.fill("#login-email", "admin@returnradar.io");
  await page.fill("#login-password", "AdminPass#2026");
  await page.click('button[type="submit"]');

  await expect(page.getByRole("heading", { name: "Overview Dashboard" })).toBeVisible();
  await expect(page.getByText("Overall Return Rate")).toBeVisible();
  await expect(page.locator("#flt-chn")).toBeVisible();

  for (const route of ALL_APP_ROUTES) {
    await page.locator(`nav[aria-label="Primary Sidebar"] a[href="${route}"]`).click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.locator("#main-content")).toBeVisible();
    // Wait for loading skeleton/spinner if present before advancing
    const loadingText = page.getByText(/Loading |Scoring |Evaluating |Fetching /i);
    if (await loadingText.count()) {
      await expect(loadingText.first()).toBeHidden({ timeout: 60_000 });
    }
  }

  await page.locator('nav[aria-label="Primary Sidebar"] a[href="/settings"]').click();
  await expect(page.getByRole("heading", { name: "Platform Settings & Security" })).toBeVisible();
  await expect(page.getByText("Backend Service Telemetry")).toBeVisible();
  await expect(page.getByText("healthy", { exact: true })).toBeVisible();
  await expect(page.getByText("System Backup & Snapshot Recovery")).toBeVisible();

  expect(pageErrors).toEqual([]);
  expect(apiErrors).toEqual([]);
});
