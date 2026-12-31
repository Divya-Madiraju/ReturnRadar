import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { SupplierAnalyticsPage } from "./SupplierAnalyticsPage";

describe("SupplierAnalyticsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("displays supplier scorecards, batch hotspots, and vendor improvement drawer", async () => {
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

    const sup = {
      supplier_id: "s1",
      code: "SUP-01",
      name: "Shenzhen Audio Works",
      region: "APAC",
      lead_time_days: 10,
      sold_units: 120,
      returned_units: 28,
      return_rate_pct: 23.3,
      defect_count: 9,
      defect_rate_pct: 7.5,
      returned_value: 4480,
      performance_score: 54.2,
      status_tier: "critical_review",
      top_return_reason: "Defective product",
      reasons_breakdown: [{ reason: "Defective product", count: 19 }],
      monthly_trend: [{ month: "2026-12", returns: 18 }],
      recommendation: "Audit Shenzhen Audio Works manufacturing batches.",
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
        if (url.includes("/api/v1/analytics/suppliers")) {
          return new Response(
            JSON.stringify({
              suppliers: [sup],
              flagged_suppliers: [sup],
              batch_analysis: [
                {
                  supplier_id: "s1",
                  supplier_name: "Shenzhen Audio Works",
                  batch_code: "B-EL-DEFECT9",
                  returned_units: 14,
                  quality_issues: 12,
                  defect_count: 7,
                  affected_skus: ["VT-ANC-11"],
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
            <SupplierAnalyticsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await screen.findByText("B-EL-DEFECT9");
    const supCells = screen.getAllByText("Shenzhen Audio Works");
    fireEvent.click(supCells[supCells.length - 1]);

    await waitFor(() => {
      expect(
        screen.getByText("Audit Shenzhen Audio Works manufacturing batches.")
      ).toBeInTheDocument();
    });
  });
});
