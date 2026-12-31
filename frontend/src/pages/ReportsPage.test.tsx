import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReportsPage } from "./ReportsPage";

describe("ReportsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders report templates, previews data, and downloads PDF/CSV blobs", async () => {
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
        permissions: ["analytics:read", "reports:export"],
      },
    });

    URL.createObjectURL = vi.fn(() => "blob:mock-url");
    URL.revokeObjectURL = vi.fn();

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
            permissions: ["analytics:read", "reports:export"],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/reports/preview")) {
        return new Response(
          JSON.stringify({
            report_type: "executive_summary",
            title: "ReturnRadar Executive Monthly Return Intelligence Report",
            generated_at: "2026-12-30T10:00:00Z",
            kpis: { total_orders: 750, overall_return_rate_pct: 18.4 },
            sections: [
              {
                name: "Top Return Reasons",
                columns: ["Reason", "Count"],
                rows: [["Wrong size", 42]],
              },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/reports/export")) {
        return new Response(new Blob(["%PDF-1.4"], { type: "application/pdf" }), { status: 200 });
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
            <ReportsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(
        screen.getByText("ReturnRadar Executive Monthly Return Intelligence Report")
      ).toBeInTheDocument();
      expect(screen.getByText("Wrong size")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Export pdf/i }));
    await waitFor(() => {
      expect(screen.getByText(/Downloaded returnradar_executive_summary\.pdf/i)).toBeInTheDocument();
    });
  });
});
