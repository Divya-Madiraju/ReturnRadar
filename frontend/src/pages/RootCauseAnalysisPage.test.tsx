import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { RootCauseAnalysisPage } from "./RootCauseAnalysisPage";

describe("RootCauseAnalysisPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders systemic root-cause dimensions and opens supporting telemetry drawer", async () => {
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
        if (url.includes("/api/v1/root-causes")) {
          return new Response(
            JSON.stringify({
              summary: {
                total_returned_units_analyzed: 140,
                preventable_returned_units: 110,
                preventable_share_pct: 78.6,
                top_systemic_driver: "Sizing Charts & Fit Clarity",
                dimensions_evaluated: 8,
              },
              root_cause_dimensions: [
                {
                  dimension: "sizing_and_fit",
                  label: "Sizing Charts & Fit Clarity",
                  severity: "critical",
                  affected_returns: 42,
                  share_of_returns_pct: 30.0,
                  financial_impact: 2850,
                  evidence: {
                    return_rate_without_sizing_chart_pct: 28.4,
                    return_rate_with_sizing_chart_pct: 9.2,
                  },
                  explanation: "Products without sizing charts exhibit a 28.4% return rate.",
                  recommended_action: "Publish garment measurement tables on apparel PDPs.",
                },
              ],
              category_root_causes: [],
              product_root_causes: [
                {
                  product_id: "p1",
                  sku: "AP-DRS-01",
                  product_name: "Silk Wrap Dress",
                  category: "Apparel",
                  supplier: "Nordic Knit",
                  batch_code: "B-AP-1",
                  returned_units: 16,
                  net_impact: 1120,
                  primary_root_cause: "sizing_and_fit",
                  secondary_root_cause: "description_accuracy",
                  has_sizing_chart: false,
                  description_accuracy_score: 0.78,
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
            <RootCauseAnalysisPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("AP-DRS-01")).toBeInTheDocument();
      expect(screen.getByText("Missing")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Inspect evidence →"));
    await waitFor(() => {
      expect(
        screen.getByText("Publish garment measurement tables on apparel PDPs.")
      ).toBeInTheDocument();
      expect(screen.getByText(/return_rate_without_sizing_chart_pct/)).toBeInTheDocument();
    });
  });
});
