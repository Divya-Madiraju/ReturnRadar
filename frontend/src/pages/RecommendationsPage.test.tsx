import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { RecommendationsPage } from "./RecommendationsPage";

describe("RecommendationsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("renders recommendations and updates status to implemented", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "analyst@returnradar.io",
        full_name: "Ana",
        role: "analyst",
        is_active: true,
        permissions: ["analytics:read", "ml:run", "risk:investigate"],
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
              email: "analyst@returnradar.io",
              full_name: "Ana",
              role: "analyst",
              is_active: true,
              permissions: ["analytics:read", "ml:run", "risk:investigate"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/recommendations/rec-1") && init?.method === "PATCH") {
          return new Response(JSON.stringify({ id: "rec-1", status: "implemented" }), {
            status: 200,
          });
        }
        if (url.includes("/api/v1/recommendations")) {
          return new Response(
            JSON.stringify({
              total: 1,
              all_count: 1,
              priority_breakdown: { critical: 1 },
              status_breakdown: { open: 1 },
              category_breakdown: { packaging_upgrade: 1 },
              items: [
                {
                  id: "rec-1",
                  problem_title: "Reinforce protective packaging for HM-CER-22",
                  category: "packaging_upgrade",
                  target_entity_type: "product",
                  target_entity_id: "p1",
                  evidence: { sku: "HM-CER-22", damaged_units: 7 },
                  recommended_action: "Use double-wall corrugated boxes with molded corner inserts.",
                  potential_impact: "Targets 7 damage return events observed ($940 historical net impact).",
                  priority: "critical",
                  status: "open",
                  created_at: "2026-12-20T10:00:00Z",
                  updated_at: "2026-12-20T10:00:00Z",
                },
              ],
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
            <RecommendationsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    fireEvent.click(await screen.findByText("Reinforce protective packaging for HM-CER-22"));
    fireEvent.click(await screen.findByRole("button", { name: "Mark Implemented" }));

    await waitFor(() => {
      expect(screen.getByText("Recommendation moved to Implemented.")).toBeInTheDocument();
    });
  });
});
