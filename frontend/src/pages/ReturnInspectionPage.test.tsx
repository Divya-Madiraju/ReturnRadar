import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnInspectionPage } from "./ReturnInspectionPage";

describe("ReturnInspectionPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("loads inspections and defect records cleanly and opens record detail", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "inspector@returnradar.io",
        full_name: "Ian",
        role: "qc_inspector",
        is_active: true,
        permissions: ["returns:read", "inspections:write"],
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "inspector@returnradar.io",
              full_name: "Ian",
              role: "qc_inspector",
              is_active: true,
              permissions: ["returns:read", "inspections:write"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/inspections/defects")) {
          return new Response(
            JSON.stringify([
              {
                id: "def-1",
                product_id: "p1",
                supplier_id: "s1",
                defect_code: "PWR_FAIL",
                severity: "high",
                batch_code: "B-EL-DEFECT9",
                description: "Intermittent power board failure",
                created_at: "2026-12-20T12:00:00Z",
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/inspections")) {
          return new Response(
            JSON.stringify({
              items: [
                {
                  id: "insp-1",
                  return_request_id: "ret-1",
                  return_item_id: "ri-1",
                  condition_grade: "like_new",
                  qc_decision: "restock",
                  restock_eligible: true,
                  repair_eligible: false,
                  disposal_required: false,
                  recovery_estimate: 145.0,
                  photo_paths: [],
                  notes: "Seal intact and tested.",
                  inspected_at: "2026-12-20T12:00:00Z",
                },
              ],
              summary: {
                total_inspections: 1,
                restock_count: 1,
                repair_count: 0,
                dispose_count: 0,
                quarantine_count: 0,
                total_recovery_estimate: 145.0,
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
            <ReturnInspectionPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText("$145.00").length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText("Restockable")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Restockable"));
    expect(await screen.findByText("Seal intact and tested.")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });

    fireEvent.click(screen.getByRole("button", { name: /Defect Records/i }));
    expect(await screen.findByText("PWR_FAIL")).toBeInTheDocument();
  });
});
