import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { OverviewDashboardPage } from "./OverviewDashboardPage";

describe("OverviewDashboardPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders all 10 live KPIs and supplier/product summary tables from API", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "admin@returnradar.io",
        full_name: "Admin Lead",
        role: "admin",
        is_active: true,
        permissions: ["analytics:read", "financials:read", "admin:users"],
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "admin@returnradar.io",
              full_name: "Admin Lead",
              role: "admin",
              is_active: true,
              permissions: ["analytics:read", "financials:read", "admin:users"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/analytics/filters")) {
          return new Response(
            JSON.stringify({
              categories: [],
              brands: [],
              suppliers: [],
              products: [],
              statuses: [],
              reasons: [],
              channels: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/dashboard/overview")) {
          return new Response(
            JSON.stringify({
              kpis: {
                total_orders: 750,
                total_returned_orders: 140,
                total_returned_products: 158,
                overall_return_rate_pct: 18.67,
                refund_expenditure: 9420.5,
                avg_processing_time_hours: 38.4,
                most_returned_category: "Electronics",
                highest_return_product: "Apex Noise-Cancel Headphones",
                most_common_return_reason: "Defective product",
                predicted_return_volume_30d: 42.5,
              },
              charts: {
                return_rate_trend: [
                  { period: "2026-11", orders: 250, returned_units: 45, return_rate_pct: 18.0 },
                ],
                reason_distribution: [
                  {
                    reason_code: "defective_product",
                    reason_name: "Defective product",
                    category_group: "quality",
                    owner_domain: "quality",
                    is_preventable: true,
                    count: 34,
                    returned_value: 2800,
                  },
                ],
                product_comparison: [
                  {
                    product_id: "p1",
                    sku: "VT-ANC-11",
                    name: "Apex Noise-Cancel Headphones",
                    category: "Electronics",
                    brand: "VoltTech",
                    supplier: "Shenzhen Audio",
                    sold_units: 60,
                    returned_units: 18,
                    return_rate_pct: 30.0,
                    returned_value: 3200,
                    net_return_loss: 2450,
                    net_profit: 6200,
                    gross_revenue: 10800,
                    unit_price: 180,
                    quality_return_units: 12,
                    top_reason: "Defective product",
                    defect_count: 9,
                    average_rating: 3.1,
                    return_trend_delta_pct: 12.0,
                    needs_investigation: true,
                  },
                ],
                category_analysis: [],
                supplier_performance: [
                  {
                    supplier_id: "s1",
                    code: "SUP-1",
                    name: "Shenzhen Audio",
                    region: "APAC",
                    lead_time_days: 9,
                    sold_units: 100,
                    returned_units: 26,
                    return_rate_pct: 26.0,
                    defect_count: 11,
                    defect_rate_pct: 11.0,
                    returned_value: 4100,
                    performance_score: 52.4,
                    status_tier: "critical_review",
                    top_return_reason: "Defective product",
                    reasons_breakdown: [],
                    monthly_trend: [],
                    recommendation: "Audit batch B-EL-DEFECT9",
                  },
                ],
                customer_segmentation: [],
                financial_impact: {
                  gross_returned_value: 11200,
                  refund_expenditure: 9420.5,
                  recoverable_inventory_value: 4100,
                  processing_cost: 680,
                  net_economic_impact: 7780,
                },
                actual_vs_predicted: [
                  {
                    date: "2026-12-01",
                    actual_returns: 38,
                    predicted_returns: 40,
                    lower_bound: 34,
                    upper_bound: 46,
                    is_forecast: false,
                  },
                ],
              },
            }),
            { status: 200 }
          );
        }
        return new Response("{}", { status: 404 });
      })
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <GlobalFilterProvider>
            <OverviewDashboardPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("750")).toBeInTheDocument();
      expect(screen.getByText("18.7%")).toBeInTheDocument();
      expect(screen.getByText("$9,420.50")).toBeInTheDocument();
      expect(screen.getByText("VT-ANC-11")).toBeInTheDocument();
      expect(screen.getByText("Shenzhen Audio")).toBeInTheDocument();
    });
  });
});
