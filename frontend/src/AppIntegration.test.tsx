import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { clearAuthSession, saveAuthSession } from "./api/client";
import { NAV_SECTIONS } from "./config/navigation";
import { AuthProvider } from "./context/AuthContext";
import { GlobalFilterProvider } from "./context/FilterContext";

function installAppFetchMock() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/health" || url.endsWith("/health")) {
        return new Response(
          JSON.stringify({
            status: "healthy",
            service: "ReturnRadar API",
            version: "1.0.0",
            environment: "development",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "admin-1",
            email: "admin@returnradar.io",
            full_name: "System Admin",
            role: "admin",
            is_active: true,
            permissions: [
              "analytics:read",
              "financials:read",
              "returns:read",
              "returns:write",
              "ml:run",
              "inspections:write",
              "policies:admin",
              "admin:users",
            ],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/analytics/filters")) {
        return new Response(
          JSON.stringify({
            categories: [{ value: "cat-1", label: "Electronics" }],
            brands: [{ value: "br-1", label: "NovaTech" }],
            suppliers: [{ value: "sup-1", label: "Apex MFG" }],
            products: [{ value: "p-1", label: "SKU-100" }],
            statuses: ["requested", "completed"],
            reasons: [{ value: "defective", label: "Defective Product" }],
            channels: ["web_store"],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/dashboard/overview")) {
        return new Response(
          JSON.stringify({
            kpis: {
              total_orders: 400,
              total_returned_orders: 48,
              total_returned_products: 52,
              overall_return_rate_pct: 12.0,
              refund_expenditure: 3200,
              avg_processing_time_hours: 36.2,
              most_returned_category: "Electronics",
              highest_return_product: "Headphones",
              most_common_return_reason: "Defective product",
              predicted_return_volume_30d: 58,
            },
            charts: {
              return_rate_trend: [
                { period: "2026-12", orders: 400, returned_units: 48, return_rate_pct: 12.0 },
              ],
              reason_distribution: [
                {
                  reason_code: "defective",
                  reason_name: "Defective product",
                  category_group: "quality",
                  owner_domain: "quality",
                  is_preventable: true,
                  count: 20,
                  returned_value: 2000,
                },
              ],
              product_comparison: [
                {
                  product_id: "p-1",
                  sku: "SKU-100",
                  name: "Headphones",
                  category: "Electronics",
                  brand: "NovaTech",
                  supplier: "Apex MFG",
                  sold_units: 120,
                  returned_units: 22,
                  return_rate_pct: 18.3,
                  returned_value: 1800,
                  net_return_loss: 1200,
                  net_profit: 4200,
                  gross_revenue: 9600,
                  unit_price: 80,
                  quality_return_units: 10,
                  top_reason: "Defective product",
                  defect_count: 6,
                  average_rating: 3.4,
                  return_trend_delta_pct: 5.0,
                  needs_investigation: true,
                },
              ],
              category_analysis: [],
              supplier_performance: [
                {
                  supplier_id: "sup-1",
                  code: "SUP-1",
                  name: "Apex MFG",
                  region: "NA",
                  lead_time_days: 7,
                  sold_units: 200,
                  returned_units: 24,
                  return_rate_pct: 12.0,
                  defect_count: 6,
                  defect_rate_pct: 3.0,
                  returned_value: 2000,
                  performance_score: 79.0,
                  status_tier: "watch",
                  top_return_reason: "Defective product",
                  reasons_breakdown: [],
                  monthly_trend: [],
                  recommendation: "Inspect batch B-01",
                },
              ],
              customer_segmentation: [],
              financial_impact: {
                gross_returned_value: 4500,
                refund_expenditure: 3200,
                recoverable_inventory_value: 1900,
                processing_cost: 420,
                net_economic_impact: 2030,
              },
              actual_vs_predicted: [],
            },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/reports/preview")) {
        return new Response(
          JSON.stringify({
            report_type: "executive_summary",
            title: "Executive Summary Report",
            generated_at: "2026-12-30T10:00:00Z",
            kpis: { total_orders: 400 },
            sections: [{ name: "Top Drivers", columns: ["Metric", "Value"], rows: [["Defective", 20]] }],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/notifications/workflows")) {
        return new Response(JSON.stringify({ total: 0, items: [] }), { status: 200 });
      }
      if (url.includes("/api/v1/notifications")) {
        return new Response(
          JSON.stringify({
            total: 1,
            unread_count: 1,
            severity_breakdown: { critical: 0, high: 1, medium: 0, low: 0 },
            items: [
              {
                id: "n-1",
                alert_type: "return_spike",
                severity: "high",
                title: "Return spike alert",
                message: "SKU-100 spike detected.",
                is_read: false,
                created_at: "2026-12-30T10:00:00Z",
              },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/admin/users")) {
        return new Response(
          JSON.stringify({ total: 1, limit: 100, offset: 0, items: [] }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/admin/roles")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/v1/admin/audit-logs")) {
        return new Response(
          JSON.stringify({ total: 0, limit: 100, offset: 0, items: [] }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({ items: [], total: 0 }), { status: 200 });
    })
  );
}

describe("AppRoutes Integration", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("redirects unauthenticated users from protected dashboard routes to login", async () => {
    render(
      <MemoryRouter
        initialEntries={["/"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AuthProvider>
          <GlobalFilterProvider>
            <AppRoutes />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Sign in to ReturnRadar/i)).toBeInTheDocument();
  });

  it("exposes all 20 navigation routes and transitions smoothly between workspace pages", async () => {
    const allItems = NAV_SECTIONS.flatMap((s) => s.items);
    expect(allItems).toHaveLength(20);
    expect(new Set(allItems.map((i) => i.path)).size).toBe(20);

    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "admin-1",
        email: "admin@returnradar.io",
        full_name: "System Admin",
        role: "admin",
        is_active: true,
        permissions: [
          "analytics:read",
          "financials:read",
          "returns:read",
          "returns:write",
          "ml:run",
          "inspections:write",
          "policies:admin",
          "admin:users",
        ],
      },
    });
    installAppFetchMock();

    render(
      <MemoryRouter
        initialEntries={["/"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AuthProvider>
          <GlobalFilterProvider>
            <AppRoutes />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect((await screen.findAllByText("12.0%")).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("link", { name: "Reports" }));
    expect(await screen.findByText("Executive Summary Report")).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("link", { name: "Notifications" })[0]);
    expect(await screen.findByText("Return spike alert")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "User & Role Management" }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "User & Role Management" })).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("link", { name: "Settings" }));
    expect(await screen.findByText("ReturnRadar API")).toBeInTheDocument();
  });
});
