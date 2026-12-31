import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { FinancialAnalyticsPage } from "./FinancialAnalyticsPage";

describe("FinancialAnalyticsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("distinguishes refund expenditure, inventory recovery, and net economic impact", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "admin@returnradar.io",
        full_name: "Admin",
        role: "admin",
        is_active: true,
        permissions: ["analytics:read", "financials:read"],
      },
    });

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "u1",
            email: "admin@returnradar.io",
            full_name: "Admin",
            role: "admin",
            is_active: true,
            permissions: ["analytics:read", "financials:read"],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/analytics/financials")) {
        return new Response(
          JSON.stringify({
            period: url.includes("period=weekly") ? "weekly" : "monthly",
            summary: {
              gross_revenue: 85000,
              gross_margin: 38000,
              total_returned_product_value: 14200,
              refund_expenditure: 9800,
              pending_refund_exposure: 4400,
              restocking_fees_recovered: 320,
              replacement_costs: 480,
              return_shipping_expenses: 620,
              reverse_logistics_costs: 340,
              return_processing_costs: 510,
              recoverable_inventory_value: 5600,
              gross_cash_outflow: 11750,
              net_economic_impact: 10230,
              inventory_recovery_rate_pct: 39.4,
              margin_erosion_pct: 26.9,
            },
            category_breakdown: [
              {
                category: "Electronics",
                returned_value: 9200,
                recoverable_value: 3400,
                processing_cost: 310,
                net_impact: 6110,
              },
            ],
            product_breakdown: [
              {
                sku: "VT-ANC-11",
                product_name: "Apex Noise-Cancel Headphones",
                category: "Electronics",
                returned_units: 18,
                returned_value: 3240,
                recoverable_value: 1100,
                processing_cost: 95,
                net_impact: 2235,
              },
            ],
            recovery_by_disposition: { restock: 4200, repair: 1400 },
            timeseries: [
              {
                period: "2026-12",
                gross_revenue: 32000,
                returned_value: 5200,
                refund_expenditure: 3900,
                recoverable_value: 2100,
                shipping_and_processing_cost: 420,
                net_economic_impact: 3520,
                net_impact_pct_of_revenue: 11.0,
              },
            ],
          }),
          { status: 200 }
        );
      }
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
    });

    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <GlobalFilterProvider>
            <FinancialAnalyticsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("$14,200.00")).toBeInTheDocument();
      expect(screen.getByText("$5,600.00")).toBeInTheDocument();
      expect(screen.getByText("$10,230.00")).toBeInTheDocument();
      expect(screen.getByText("VT-ANC-11")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "weekly" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("period=weekly"),
        expect.anything()
      );
    });
  });
});
