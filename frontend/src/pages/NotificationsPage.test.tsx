import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { NotificationsPage } from "./NotificationsPage";

describe("NotificationsPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("loads alerts and workflow logs, evaluates rules, marks read, and runs a workflow", async () => {
    saveAuthSession({
      access_token: "tok",
      refresh_token: "ref",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u1",
        email: "analyst@returnradar.io",
        full_name: "Lead Analyst",
        role: "senior_analyst",
        is_active: true,
        permissions: ["analytics:read", "ml:run"],
      },
    });

    let readDone = false;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              email: "analyst@returnradar.io",
              full_name: "Lead Analyst",
              role: "senior_analyst",
              is_active: true,
              permissions: ["analytics:read", "ml:run"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/notifications/evaluate") && init?.method === "POST") {
          return new Response(JSON.stringify({ alerts_created: 2 }), { status: 200 });
        }
        if (url.includes("/api/v1/notifications/n1/read") && init?.method === "PATCH") {
          readDone = true;
          return new Response(JSON.stringify({ id: "n1", is_read: true }), { status: 200 });
        }
        if (url.includes("/api/v1/notifications/workflows/run") && init?.method === "POST") {
          return new Response(
            JSON.stringify({ status: "completed", items_processed: 48 }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/notifications/workflows")) {
          return new Response(
            JSON.stringify({
              total: 1,
              items: [
                {
                  id: "wf-1",
                  workflow_name: "automated_return_summary",
                  trigger_type: "manual",
                  status: "completed",
                  started_at: "2026-12-28T08:00:00Z",
                  completed_at: "2026-12-28T08:00:02Z",
                  items_processed: 120,
                  summary: { return_rate_pct: 12.4 },
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/notifications")) {
          return new Response(
            JSON.stringify({
              total: 1,
              unread_count: readDone ? 0 : 1,
              severity_breakdown: { critical: 0, high: 1, medium: 0, low: 0 },
              items: [
                {
                  id: "n1",
                  alert_type: "return_spike",
                  severity: "high",
                  title: "Return volume spike in Footwear",
                  message: "7-day rolling return rate rose 2.1x above baseline.",
                  entity_type: "category",
                  entity_id: "cat-foot",
                  is_read: readDone,
                  read_at: readDone ? "2026-12-30T10:00:00Z" : null,
                  created_at: "2026-12-30T09:00:00Z",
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
            <NotificationsPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Return volume spike in Footwear")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Evaluate Alert Rules" }));
    await waitFor(() =>
      expect(
        screen.getByText("Alert rules evaluation completed (2 new alerts created).")
      ).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: "Mark Read" }));
    await waitFor(() => expect(screen.getByText("Acknowledged")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Automation Workflows/i }));
    expect(await screen.findByText("Alert Rules Evaluation")).toBeInTheDocument();

    const runButtons = screen.getAllByRole("button", { name: "Run Workflow" });
    fireEvent.click(runButtons[0]);
    await waitFor(() =>
      expect(
        screen.getByText('Executed workflow "Alert Rules Evaluation" (48 records processed).')
      ).toBeInTheDocument()
    );
  });
});
