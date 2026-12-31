import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { AnomalyDetectionPage } from "./AnomalyDetectionPage";

describe("AnomalyDetectionPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("loads anomaly alerts & advisory risk cases and transitions anomaly status", async () => {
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
        if (url.includes("/api/v1/anomalies/anom-1/status") && init?.method === "PATCH") {
          return new Response(JSON.stringify({ id: "anom-1", status: "investigating" }), {
            status: 200,
          });
        }
        if (url.includes("/api/v1/anomalies")) {
          return new Response(
            JSON.stringify({
              total: 1,
              all_count: 1,
              open_count: 1,
              severity_breakdown: { critical: 1 },
              type_breakdown: { daily_return_spike: 1 },
              items: [
                {
                  id: "anom-1",
                  anomaly_type: "daily_return_spike",
                  entity_type: "day",
                  entity_id: "2026-12-22",
                  severity: "critical",
                  anomaly_score: 4.1,
                  expected_value: 4.5,
                  observed_value: 19.0,
                  explanation: "Spike of 19 returns vs baseline 4.5",
                  status: "open",
                  detected_at: "2026-12-22T10:00:00Z",
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/risk-assessments")) {
          return new Response(
            JSON.stringify({
              total: 1,
              all_count: 1,
              tier_breakdown: { high: 1 },
              status_breakdown: { pending_review: 1 },
              items: [
                {
                  id: "r1",
                  subject_type: "customer",
                  subject_id: "c1",
                  subject: { id: "c1", label: "Jordan Synth", email: "jo***@synthetic.test" },
                  risk_score: 74.5,
                  risk_tier: "high",
                  signals: [
                    {
                      signal: "repeated_high_value_returns",
                      weight: 22,
                      observed: 480,
                      baseline: 400,
                      detail: "$480 returned",
                    },
                  ],
                  explanation: "Advisory indicator only.",
                  investigation_status: "pending_review",
                  updated_at: "2026-12-22T10:00:00Z",
                },
              ],
            }),
            { status: 200 }
          );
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
      })
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <GlobalFilterProvider>
            <AnomalyDetectionPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    const row = await screen.findByText("Daily Return Spike");
    fireEvent.click(row);
    fireEvent.click(await screen.findByRole("button", { name: "Mark investigating" }));

    await waitFor(() => {
      expect(screen.getByText("Anomaly updated to investigating.")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Fraud Risk Investigations/i }));
    expect(await screen.findByText("Jordan Synth")).toBeInTheDocument();
  });
});
