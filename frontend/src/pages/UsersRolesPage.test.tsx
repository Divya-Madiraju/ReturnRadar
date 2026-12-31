import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { UsersRolesPage } from "./UsersRolesPage";

describe("UsersRolesPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("manages users, views RBAC permission matrix, and inspects audit logs", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "admin-1",
        email: "admin@returnradar.io",
        full_name: "Platform Admin",
        role: "admin",
        is_active: true,
        permissions: ["admin:users", "analytics:read", "financials:read"],
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "admin-1",
              email: "admin@returnradar.io",
              full_name: "Platform Admin",
              role: "admin",
              is_active: true,
              permissions: ["admin:users", "analytics:read", "financials:read"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/admin/users/u-2") && init?.method === "PATCH") {
          return new Response(
            JSON.stringify({
              id: "u-2",
              email: "ops@returnradar.io",
              full_name: "Jordan Lee",
              role: "operations_manager",
              department: "Reverse Logistics",
              is_active: true,
              permissions: ["analytics:read", "returns:write"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/admin/users") && init?.method === "POST") {
          return new Response(
            JSON.stringify({
              id: "u-3",
              email: "maya@returnradar.io",
              full_name: "Maya Patel",
              role: "analyst",
              department: "Risk Ops",
              is_active: true,
              permissions: ["analytics:read"],
            }),
            { status: 201 }
          );
        }
        if (url.includes("/api/v1/admin/users")) {
          return new Response(
            JSON.stringify({
              total: 2,
              limit: 100,
              offset: 0,
              items: [
                {
                  id: "admin-1",
                  email: "admin@returnradar.io",
                  full_name: "Platform Admin",
                  role: "admin",
                  department: "Security",
                  is_active: true,
                  permissions: ["admin:users", "analytics:read"],
                  last_login_at: "2026-12-30T09:00:00Z",
                },
                {
                  id: "u-2",
                  email: "ops@returnradar.io",
                  full_name: "Jordan Lee",
                  role: "analyst",
                  department: "Operations",
                  is_active: true,
                  permissions: ["analytics:read"],
                  last_login_at: "2026-12-29T12:00:00Z",
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/admin/roles")) {
          return new Response(
            JSON.stringify([
              {
                id: "r1",
                name: "admin",
                description: "Full administrative access",
                is_system: true,
                permissions: ["admin:users", "analytics:read", "returns:write"],
              },
              {
                id: "r2",
                name: "operations_manager",
                description: "Operations management",
                is_system: true,
                permissions: ["analytics:read", "returns:write"],
              },
              {
                id: "r3",
                name: "analyst",
                description: "Read analytics",
                is_system: true,
                permissions: ["analytics:read"],
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/admin/audit-logs")) {
          return new Response(
            JSON.stringify({
              total: 1,
              limit: 100,
              offset: 0,
              items: [
                {
                  id: "aud-1",
                  actor_user_id: "admin-1",
                  action: "admin.user_updated",
                  entity_type: "user",
                  entity_id: "u-2",
                  ip_address: "127.0.0.1",
                  details: { role_name: "operations_manager" },
                  created_at: "2026-12-30T10:00:00Z",
                },
              ],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );

    render(
      <MemoryRouter>
        <AuthProvider>
          <GlobalFilterProvider>
            <UsersRolesPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Jordan Lee")).toBeInTheDocument();

    const editBtns = screen.getAllByRole("button", { name: "Edit" });
    fireEvent.click(editBtns[1]);
    expect(await screen.findByText("Edit User · Jordan Lee")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Save Changes" }));
    await waitFor(() =>
      expect(
        screen.getByText('Updated account "ops@returnradar.io" (Operations Manager).')
      ).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: "Create User" }));
    fireEvent.change(screen.getByPlaceholderText("operator@returnradar.io"), {
      target: { value: "maya@returnradar.io" },
    });
    fireEvent.change(screen.getByPlaceholderText("Maya Patel"), {
      target: { value: "Maya Patel" },
    });
    fireEvent.change(screen.getByPlaceholderText("Minimum 8 characters"), {
      target: { value: "SecurePass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));
    await waitFor(() =>
      expect(
        screen.getByText('Created platform user "maya@returnradar.io" with role Analyst.')
      ).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: /RBAC Role Matrix/i }));
    expect(await screen.findByText("admin:users")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Audit Logs/i }));
    expect(await screen.findByText("admin.user_updated")).toBeInTheDocument();
  });
});
