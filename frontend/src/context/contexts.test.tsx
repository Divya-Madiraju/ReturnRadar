import { act, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession } from "../api/client";
import { AuthProvider, useAuth } from "./AuthContext";
import { GlobalFilterProvider, useGlobalFilters } from "./FilterContext";

function ContextProbe() {
  const { user, login, logout, hasPermission } = useAuth();
  const { filters, options, activeFilterCount, setFilter, resetFilters } = useGlobalFilters();

  return (
    <div>
      <span data-testid="user-email">{user?.email ?? "anon"}</span>
      <span data-testid="can-ml">{String(hasPermission("ml:run"))}</span>
      <span data-testid="filter-count">{activeFilterCount}</span>
      <span data-testid="cat-opt-count">{options?.categories.length ?? 0}</span>
      <span data-testid="channel-val">{filters.sales_channel ?? "all"}</span>
      <button onClick={() => void login("analyst@returnradar.io", "AnalystPass#2026")}>
        Login
      </button>
      <button onClick={() => setFilter("sales_channel", "web_store")}>SetChannel</button>
      <button onClick={() => resetFilters()}>ResetFilters</button>
      <button onClick={() => logout()}>Logout</button>
    </div>
  );
}

describe("AuthProvider & GlobalFilterProvider", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("handles login, permission resolution, filter state, and logout cleanly", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/api/v1/auth/login")) {
        return new Response(
          JSON.stringify({
            access_token: "acc-123",
            refresh_token: "ref-123",
            token_type: "bearer",
            expires_in_minutes: 45,
            user: {
              id: "u1",
              email: "analyst@returnradar.io",
              full_name: "Ana Analyst",
              role: "analyst",
              is_active: true,
              permissions: ["analytics:read", "ml:run"],
            },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/analytics/filters")) {
        return new Response(
          JSON.stringify({
            categories: [{ value: "c1", label: "Electronics" }],
            brands: [],
            suppliers: [],
            products: [],
            statuses: ["Completed"],
            reasons: [],
            channels: ["web_store", "mobile_app"],
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);

    render(
      <AuthProvider>
        <GlobalFilterProvider>
          <ContextProbe />
        </GlobalFilterProvider>
      </AuthProvider>
    );

    expect(screen.getByTestId("user-email")).toHaveTextContent("anon");

    await act(async () => {
      screen.getByText("Login").click();
    });

    await waitFor(() => {
      expect(screen.getByTestId("user-email")).toHaveTextContent("analyst@returnradar.io");
      expect(screen.getByTestId("can-ml")).toHaveTextContent("true");
      expect(screen.getByTestId("cat-opt-count")).toHaveTextContent("1");
    });

    act(() => {
      screen.getByText("SetChannel").click();
    });
    expect(screen.getByTestId("filter-count")).toHaveTextContent("1");
    expect(screen.getByTestId("channel-val")).toHaveTextContent("web_store");

    act(() => {
      screen.getByText("ResetFilters").click();
    });
    expect(screen.getByTestId("filter-count")).toHaveTextContent("0");

    act(() => {
      screen.getByText("Logout").click();
    });
    expect(screen.getByTestId("user-email")).toHaveTextContent("anon");
  });
});
