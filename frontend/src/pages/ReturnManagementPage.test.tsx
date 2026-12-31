import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnManagementPage } from "./ReturnManagementPage";

describe("ReturnManagementPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("displays RMA list and executes workflow stage transition in detail drawer", async () => {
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
        permissions: ["returns:read", "returns:write", "returns:approve", "analytics:read"],
      },
    });

    const sampleRma = {
      id: "ret-1",
      return_number: "RMA-2026-0091",
      order_id: "ord-1",
      customer_id: "cust-1",
      status: "Requested",
      resolution_type: "refund",
      requested_at: "2026-12-20T10:00:00Z",
      policy_eligible: true,
      items: [
        {
          id: "ri-1",
          order_item_id: "oi-1",
          product_id: "p-1",
          reason_id: "rs-1",
          quantity: 1,
          unit_price: 120,
          condition_reported: "opened",
          recovery_value: 72,
          processing_cost: 4.5,
          restocked_qty: 0,
        },
      ],
      status_history: [{ to_status: "Requested", actor: "portal" }],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "admin@returnradar.io",
              full_name: "Admin",
              role: "admin",
              is_active: true,
              permissions: ["returns:read", "returns:write", "returns:approve", "analytics:read"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/returns/ret-1/transition") && init?.method === "POST") {
          return new Response(JSON.stringify({ ...sampleRma, status: "Approved" }), {
            status: 200,
          });
        }
        if (url.includes("/api/v1/returns")) {
          return new Response(
            JSON.stringify({ items: [sampleRma], total: 1, limit: 100, offset: 0 }),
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
            <ReturnManagementPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    const rowCell = await screen.findByText("RMA-2026-0091");
    fireEvent.click(rowCell);

    const approveBtn = await screen.findByRole("button", { name: "Move to Approved" });
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(screen.getByText("Updated status to Approved")).toBeInTheDocument();
    });
  });
});
