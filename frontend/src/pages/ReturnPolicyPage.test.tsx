import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnPolicyPage } from "./ReturnPolicyPage";

describe("ReturnPolicyPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("loads return policies, inspects version history, and resolves policy violations", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "manager@returnradar.io",
        full_name: "Manager",
        role: "return_manager",
        is_active: true,
        permissions: ["returns:read", "policies:admin"],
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
              email: "manager@returnradar.io",
              full_name: "Manager",
              role: "return_manager",
              is_active: true,
              permissions: ["returns:read", "policies:admin"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/policies/violations/v1/resolve") && init?.method === "PATCH") {
          return new Response(
            JSON.stringify({
              id: "v1",
              return_request_id: "r1",
              violation_type: "late_window",
              severity: "medium",
              details: "Returned 9 days late",
              resolved: true,
              created_at: "2026-12-20T10:00:00Z",
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/policies/violations")) {
          return new Response(
            JSON.stringify([
              {
                id: "v1",
                return_request_id: "r1",
                violation_type: "late_window",
                severity: "medium",
                details: "Returned 9 days late",
                resolved: false,
                created_at: "2026-12-20T10:00:00Z",
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/policies/pol-1/versions")) {
          return new Response(
            JSON.stringify([
              {
                id: "ver-1",
                policy_id: "pol-1",
                version_number: 2,
                config_snapshot: {},
                change_reason: "Tightened electronics window",
                created_at: "2026-12-15T10:00:00Z",
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/policies")) {
          return new Response(
            JSON.stringify([
              {
                id: "pol-1",
                name: "Standard Electronics 30d",
                scope: "global",
                return_window_days: 30,
                allow_refund: true,
                allow_exchange: true,
                allow_replacement: true,
                restocking_fee_pct: 5,
                required_condition: "original_packaging",
                active_version: 2,
                is_active: true,
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            categories: [],
            brands: [],
            suppliers: [],
            products: [{ value: "p1", label: "VT-ANC-11" }],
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
            <ReturnPolicyPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    fireEvent.click(await screen.findByText("Standard Electronics 30d"));
    expect(await screen.findByText("Tightened electronics window")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });

    fireEvent.click(screen.getByRole("button", { name: /Policy Violations/i }));
    fireEvent.click(await screen.findByText("Resolve"));
    await waitFor(() => {
      expect(screen.getByText(/Marked violation \(late_window\) resolved/i)).toBeInTheDocument();
    });
  });
});
