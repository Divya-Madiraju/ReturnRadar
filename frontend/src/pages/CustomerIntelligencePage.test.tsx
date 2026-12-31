import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { CustomerIntelligencePage } from "./CustomerIntelligencePage";

describe("CustomerIntelligencePage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders explainable customer intelligence, masked PII, and detail history", async () => {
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

    const sampleCust = {
      customer_id: "c1",
      external_ref: "CUST-0042",
      full_name: "Taylor Mercer",
      email: "ta***@example.com",
      phone: "***-***-1122",
      region: "North America",
      segment: "frequent_returner",
      total_orders: 8,
      total_returns: 4,
      return_rate_pct: 50.0,
      gross_clv: 1200,
      returned_value: 480,
      net_clv: 720,
      top_return_reason: "Wrong size",
      satisfaction_indicator: 2.3,
      risk_indicator_level: "review_recommended",
      explainable_indicators: ["Repeated returns (4 of 8 orders)", "Elevated cumulative return value ($480.00)"],
      automated_action_taken: "none_advisory_only",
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
        if (url.includes("/api/v1/analytics/customers/c1")) {
          return new Response(
            JSON.stringify({
              profile: sampleCust,
              return_history: [
                {
                  return_number: "RMA-CUST-9",
                  status: "Completed",
                  resolution_type: "exchange",
                  requested_at: "2026-12-19T08:00:00Z",
                  reason: "Wrong size",
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/analytics/customers")) {
          return new Response(
            JSON.stringify({
              customers: [sampleCust],
              repeat_returners: [sampleCust],
              segmentation: [
                {
                  segment: "frequent_returner",
                  customer_count: 1,
                  total_orders: 8,
                  total_returns: 4,
                  return_rate_pct: 50.0,
                  net_clv_total: 720,
                  returned_value: 480,
                },
              ],
              summary: {
                active_customers: 1,
                repeat_returner_count: 1,
                review_recommended_count: 1,
              },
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
            <CustomerIntelligencePage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    const custCell = await screen.findByText("Taylor Mercer");
    expect(screen.getByText("ta***@example.com")).toBeInTheDocument();
    expect(screen.getByText(/never trigger automated account blocks/i)).toBeInTheDocument();

    fireEvent.click(custCell);
    await waitFor(() => {
      expect(screen.getByText("RMA-CUST-9")).toBeInTheDocument();
      expect(screen.getByText(/Repeated returns \(4 of 8 orders\)/)).toBeInTheDocument();
    });
  });
});
