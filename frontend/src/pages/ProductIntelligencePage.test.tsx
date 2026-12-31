import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ProductIntelligencePage } from "./ProductIntelligencePage";

describe("ProductIntelligencePage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders SKU leaderboards, switches tabs, and loads SKU drilldown history", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "analyst@returnradar.io",
        full_name: "Ana",
        role: "analyst",
        is_active: true,
        permissions: ["analytics:read"],
      },
    });

    const sampleSku = {
      product_id: "prod-1",
      sku: "VT-ANC-11",
      name: "Apex Noise-Cancel Headphones",
      category: "Electronics",
      brand: "VoltTech",
      supplier: "Shenzhen Audio",
      batch_code: "B-EL-DEFECT9",
      unit_price: 180,
      average_rating: 3.1,
      sold_units: 60,
      returned_units: 18,
      return_rate_pct: 30.0,
      return_trend_delta_pct: 12.0,
      gross_revenue: 10800,
      returned_value: 3240,
      net_return_loss: 2500,
      net_profit: 5800,
      defect_count: 8,
      quality_return_units: 14,
      top_reason: "Defective product",
      needs_investigation: true,
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "analyst@returnradar.io",
              full_name: "Ana",
              role: "analyst",
              is_active: true,
              permissions: ["analytics:read"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/analytics/products/prod-1")) {
          return new Response(
            JSON.stringify({
              summary: sampleSku,
              return_history: [
                {
                  return_number: "RMA-SKU-1",
                  status: "Completed",
                  requested_at: "2026-12-21T08:00:00Z",
                  quantity: 1,
                  condition_reported: "damaged",
                  reason: "Defective product",
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/analytics/products")) {
          return new Response(
            JSON.stringify({
              products: [sampleSku],
              highest_return_products: [sampleSku],
              lowest_return_products: [],
              rising_return_products: [sampleSku],
              recurring_defect_products: [sampleSku],
              investigation_candidates: [sampleSku],
              category_comparisons: [
                {
                  category: "Electronics",
                  sold_units: 60,
                  returned_units: 18,
                  return_rate_pct: 30.0,
                  returned_value: 3240,
                },
              ],
              brand_comparisons: [
                {
                  brand: "VoltTech",
                  sold_units: 60,
                  returned_units: 18,
                  return_rate_pct: 30.0,
                  returned_value: 3240,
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
      })
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <GlobalFilterProvider>
            <ProductIntelligencePage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await screen.findByText("VT-ANC-11");
    expect(screen.getByText("Investigate")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Lowest Return" }));
    expect(screen.getByText("No matching records found.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Needs Investigation" }));
    fireEvent.click(await screen.findByText("VT-ANC-11"));

    await waitFor(() => {
      expect(screen.getByText("RMA-SKU-1")).toBeInTheDocument();
      expect(screen.getByText("$5,800.00")).toBeInTheDocument();
    });
  });
});
