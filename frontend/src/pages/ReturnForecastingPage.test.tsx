import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnForecastingPage } from "./ReturnForecastingPage";

describe("ReturnForecastingPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders forecast metrics, category breakdown, and executes persist workflow", async () => {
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
        permissions: ["analytics:read", "ml:run"],
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "analyst@returnradar.io",
              full_name: "Ana",
              role: "analyst",
              is_active: true,
              permissions: ["analytics:read", "ml:run"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/forecasting/run") && init?.method === "POST") {
          return new Response(JSON.stringify({ status: "completed", summaries: {} }), {
            status: 200,
          });
        }
        if (url.includes("/api/v1/forecasting")) {
          return new Response(
            JSON.stringify({
              granularity: "weekly",
              scope_type: "global",
              scope_id: "all",
              model_name: "HoltWintersSeasonal",
              metrics: { mae: 2.1, rmse: 2.9, smape_pct: 14.5 },
              actual_vs_predicted: [
                {
                  date: "2026-12-20",
                  actual_returns: 18,
                  predicted_returns: 17.4,
                  lower_bound: 13.0,
                  upper_bound: 21.8,
                  is_forecast: false,
                },
              ],
              forecast: [
                {
                  date: "2026-12-27",
                  predicted_returns: 19.2,
                  lower_bound: 14.5,
                  upper_bound: 23.9,
                },
              ],
              predicted_horizon_total: 152.4,
              category_forecasts: [
                {
                  category_id: "c1",
                  category: "Electronics",
                  predicted_horizon_total: 64.0,
                  model_name: "HoltWintersSeasonal",
                },
              ],
            }),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            categories: [{ value: "c1", label: "Electronics" }],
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
            <ReturnForecastingPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("HoltWintersSeasonal")).toBeInTheDocument();
      expect(screen.getByText("152.4")).toBeInTheDocument();
      expect(screen.getByText("2026-12-27")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Persist Forecasts" }));
    await waitFor(() => {
      expect(screen.getByText(/Persisted daily, weekly, and monthly forecasts/i)).toBeInTheDocument();
    });
  });
});
