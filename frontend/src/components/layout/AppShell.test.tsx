import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { NAV_SECTIONS } from "../../config/navigation";
import { AuthProvider } from "../../context/AuthContext";
import { GlobalFilterProvider } from "../../context/FilterContext";
import { saveAuthSession } from "../../api/client";
import { AppShell } from "./AppShell";

describe("AppShell & GlobalFilterBar", () => {
  it("renders all 20 navigation pages for admin and supports global filter changes", async () => {
    saveAuthSession({
      access_token: "test-token",
      refresh_token: "test-refresh",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "admin-1",
        email: "admin@returnradar.io",
        full_name: "Admin Lead",
        role: "admin",
        is_active: true,
        permissions: ["analytics:read", "financials:read", "admin:users"],
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: RequestInfo | URL) => {
        const s = String(url);
        if (s.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "admin-1",
              email: "admin@returnradar.io",
              full_name: "Admin Lead",
              role: "admin",
              is_active: true,
              permissions: ["analytics:read", "financials:read", "admin:users"],
            }),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            categories: [{ value: "cat-1", label: "Electronics" }],
            brands: [],
            suppliers: [],
            products: [],
            statuses: ["Completed"],
            reasons: [],
            channels: ["web_store"],
          }),
          { status: 200 }
        );
      })
    );

    const totalItems = NAV_SECTIONS.reduce((acc, sec) => acc + sec.items.length, 0);
    expect(totalItems).toBe(20);

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <GlobalFilterProvider>
            <AppShell title="Overview Dashboard" showFilterBar>
              <div>Body Content</div>
            </AppShell>
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: "Overview Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("Root Cause Analysis")).toBeInTheDocument();
    expect(screen.getByText("Return Policy Management")).toBeInTheDocument();
    expect(screen.getByText("User & Role Management")).toBeInTheDocument();

    await screen.findByText("web store");
    const channelSelect = screen.getByLabelText("Sales Channel") as HTMLSelectElement;
    fireEvent.change(channelSelect, { target: { value: "web_store" } });
    expect(await screen.findByText("1 active")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Clear filters"));
    expect(screen.queryByText("1 active")).not.toBeInTheDocument();
  });
});
