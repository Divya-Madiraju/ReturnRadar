import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnAnalyticsPage } from "./ReturnAnalyticsPage";

describe("ReturnAnalyticsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("loads reason taxonomy & trends and switches granularity", async () => {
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

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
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
      if (url.includes("/api/v1/analytics/reasons")) {
        return new Response(
          JSON.stringify({
            total_returned_units: 145,
            preventable_units: 112,
            preventable_share_pct: 77.2,
            distribution: [
              {
                reason_code: "wrong_size",
                reason_name: "Wrong size",
                category_group: "sizing_fit",
                owner_domain: "merchandising",
                is_preventable: true,
                count: 44,
                returned_value: 2900,
                share_pct: 30.3,
              },
            ],
            category_breakdown: [
              {
                category: "Apparel",
                total_returned_units: 50,
                top_reason: "Wrong size",
                top_reason_count: 35,
                reasons: [{ reason: "Wrong size", count: 35 }],
              },
            ],
            product_breakdown: [],
            monthly_trends: [],
            recurring_issues: [
              {
                reason_code: "wrong_size",
                reason_name: "Wrong size",
                owner_domain: "merchandising",
                recent_30d_count: 20,
                prior_30d_count: 10,
                growth_pct: 100.0,
                share_pct: 30.3,
                is_preventable: true,
              },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/analytics/trends")) {
        return new Response(
          JSON.stringify({
            granularity: url.includes("weekly") ? "weekly" : "monthly",
            series: [
              {
                period: "2026-12",
                sold_units: 400,
                returned_units: 60,
                return_rate_pct: 15.0,
                returned_value: 3100,
              },
            ],
            weekday_seasonality: [{ day: "Monday", returned_units: 22 }],
            festival_comparison: { peak_holiday_months_returns: 48, regular_months_returns: 97 },
            launch_cohort_analysis: { first_60_days_returns: 32, mature_sku_returns: 113 },
            period_comparison: {
              current_30d_returned: 45,
              prior_30d_returned: 35,
              current_30d_return_rate_pct: 16.5,
              prior_30d_return_rate_pct: 14.0,
              rate_delta_pct: 2.5,
            },
            category_trends: [],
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
            <ReturnAnalyticsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("145")).toBeInTheDocument();
      expect(screen.getByText("Apparel")).toBeInTheDocument();
      expect(screen.getByText("+100%")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "weekly" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("granularity=weekly"),
        expect.anything()
      );
    });
  });
});
