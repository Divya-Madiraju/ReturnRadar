import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { SettingsPage } from "./SettingsPage";

describe("SettingsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("displays authenticated user profile, health status, and validates password rotation", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "ops@returnradar.io",
        full_name: "Ops Lead",
        role: "operations_manager",
        is_active: true,
        permissions: ["analytics:read", "returns:write"],
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/health" || url.endsWith("/health")) {
          return new Response(
            JSON.stringify({
              status: "healthy",
              service: "ReturnRadar API",
              version: "1.0.0",
              environment: "development",
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "ops@returnradar.io",
              full_name: "Ops Lead",
              role: "operations_manager",
              is_active: true,
              permissions: ["analytics:read", "returns:write"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/auth/change-password") && init?.method === "POST") {
          return new Response(
            JSON.stringify({ message: "Password updated successfully" }),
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
            <SettingsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("ReturnRadar API")).toBeInTheDocument();
    expect(screen.getAllByText("Ops Lead").length).toBeGreaterThan(0);

    fireEvent.change(screen.getByLabelText("Current Password"), {
      target: { value: "OldPassword123!" },
    });
    fireEvent.change(screen.getByLabelText("New Password"), {
      target: { value: "NewPassword123!" },
    });
    fireEvent.change(screen.getByLabelText("Confirm New Password"), {
      target: { value: "Mismatch123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update Password" }));
    expect(
      await screen.findByText("New password and confirmation do not match.")
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Confirm New Password"), {
      target: { value: "NewPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update Password" }));
    await waitFor(() =>
      expect(screen.getByText("Password updated successfully")).toBeInTheDocument()
    );
  });
});
