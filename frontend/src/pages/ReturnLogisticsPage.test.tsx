import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnLogisticsPage } from "./ReturnLogisticsPage";

describe("ReturnLogisticsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders courier SLA analytics and updates shipment milestone", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "logistics@returnradar.io",
        full_name: "Log Lead",
        role: "logistics_coordinator",
        is_active: true,
        permissions: ["returns:read", "logistics:write"],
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
              email: "logistics@returnradar.io",
              full_name: "Log Lead",
              role: "logistics_coordinator",
              is_active: true,
              permissions: ["returns:read", "logistics:write"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/logistics/shipments/shp-1/status") && init?.method === "PATCH") {
          return new Response(JSON.stringify({ id: "shp-1", status: "received" }), {
            status: 200,
          });
        }
        if (url.includes("/api/v1/logistics")) {
          return new Response(
            JSON.stringify({
              shipments: [
                {
                  id: "shp-1",
                  return_request_id: "ret-1",
                  tracking_number: "RR-TRK-9901",
                  courier: "EcoFreight",
                  status: "in_transit",
                  pickup_scheduled_at: "2026-12-18T09:00:00Z",
                  pickup_failed: false,
                  shipping_cost: 9.0,
                  reverse_logistics_cost: 4.5,
                  transit_hours: 44.2,
                },
              ],
              courier_performance: [
                {
                  courier: "EcoFreight",
                  shipments: 12,
                  received: 10,
                  failed_pickups: 1,
                  pickup_failure_rate_pct: 8.3,
                  avg_transit_hours: 44.2,
                  total_shipping_cost: 108,
                  total_reverse_logistics_cost: 54,
                  avg_cost_per_shipment: 13.5,
                },
              ],
              warehouse_receiving: [{ warehouse: "East Hub", shipments: 10 }],
              summary: {
                total_shipments: 12,
                failed_pickups: 1,
                pickup_failure_rate_pct: 8.3,
                total_logistics_spend: 162,
              },
            }),
            { status: 200 }
          );
        }
        return new Response("{}", { status: 200 });
      })
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <GlobalFilterProvider>
            <ReturnLogisticsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    fireEvent.click(await screen.findByText("RR-TRK-9901"));
    fireEvent.click(await screen.findByRole("button", { name: "Mark received" }));

    await waitFor(() => {
      expect(screen.getByText("Shipment RR-TRK-9901 updated to received.")).toBeInTheDocument();
    });
  });
});
