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
        role: "admin",
        is_active: true,
        permissions: ["analytics:read", "returns:write", "admin:backup"],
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
              role: "admin",
              is_active: true,
              permissions: ["analytics:read", "returns:write", "admin:backup"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/admin/backup/verify") && init?.method === "POST") {
          return new Response(
            JSON.stringify({
              valid: true,
              filename: "snap_01.json",
              expected_checksum: "abc123def456",
              actual_checksum: "abc123def456",
              counts_match: true,
              total_records: 320,
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/admin/backup") && init?.method === "POST") {
          return new Response(
            JSON.stringify({
              filename: "snap_01.json",
              created_at: "2026-12-30T11:00:00Z",
              created_by: "ops@returnradar.io",
              size_bytes: 2048,
              total_records: 320,
              sha256_checksum: "abc123def4560000111122223333",
            }),
            { status: 201 }
          );
        }
        if (url.includes("/api/v1/admin/backup")) {
          return new Response(
            JSON.stringify({
              total: 1,
              items: [
                {
                  filename: "snap_01.json",
                  created_at: "2026-12-30T11:00:00Z",
                  created_by: "ops@returnradar.io",
                  size_bytes: 2048,
                  total_records: 320,
                  sha256_checksum: "abc123def4560000111122223333",
                },
              ],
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

    expect(await screen.findByText("snap_01.json")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create Snapshot" }));
    await waitFor(() =>
      expect(
        screen.getByText(/Created backup snapshot snap_01\.json \(320 records/i)
      ).toBeInTheDocument()
    );
    fireEvent.click(screen.getByRole("button", { name: "Verify" }));
    await waitFor(() =>
      expect(
        screen.getByText(/Checksum verified cleanly for snap_01\.json/i)
      ).toBeInTheDocument()
    );
  });
});
