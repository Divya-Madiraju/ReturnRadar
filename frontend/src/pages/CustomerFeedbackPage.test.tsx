import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { CustomerFeedbackPage } from "./CustomerFeedbackPage";

describe("CustomerFeedbackPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("loads feedback analytics and classifies custom comment via offline NLP endpoint", async () => {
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
        permissions: ["analytics:read", "ml:run"],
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
              permissions: ["analytics:read", "ml:run"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/feedback/score") && init?.method === "POST") {
          return new Response(
            JSON.stringify({
              sentiment_label: "negative",
              sentiment_score: -0.88,
              complaint_category: "packaging_damage",
              keywords: ["crushed", "shattered"],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/feedback")) {
          return new Response(
            JSON.stringify({
              summary: {
                total_feedback: 14,
                total_reviews: 20,
                negative_count: 8,
                neutral_count: 4,
                positive_count: 2,
                negative_feedback_pct: 57.1,
                avg_sentiment_score: -0.42,
                avg_review_rating: 3.65,
              },
              complaint_breakdown: [
                { complaint_category: "packaging_damage", count: 6, avg_sentiment: -0.75 },
              ],
              product_dissatisfaction: [
                {
                  product_id: "p1",
                  sku: "HM-GLS-04",
                  product_name: "Borosilicate Decanter",
                  category: "Home",
                  feedback_count: 6,
                  negative_count: 5,
                  negative_share_pct: 83.3,
                  avg_sentiment: -0.72,
                  avg_review_rating: 2.4,
                  top_complaint_theme: "packaging_damage",
                },
              ],
              monthly_trends: [
                { month: "2026-12", negative: 8, neutral: 4, positive: 2, total: 14, negative_rate_pct: 57.1 },
              ],
              feedback_items: [
                {
                  id: "f1",
                  product_id: "p1",
                  sku: "HM-GLS-04",
                  product_name: "Borosilicate Decanter",
                  category: "Home",
                  feedback_text: "Outer box crushed and glass cracked.",
                  sentiment_label: "negative",
                  sentiment_score: -0.74,
                  complaint_category: "packaging_damage",
                  channel: "return_portal",
                  created_at: "2026-12-20T09:00:00Z",
                },
              ],
              review_items: [],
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
            <CustomerFeedbackPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Outer box crushed and glass cracked.")).toBeInTheDocument();
      expect(screen.getByText("57.1%")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText(/Paste sample review/i), {
      target: { value: "Crushed box shattered my order" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Analyze Sentiment" }));

    await waitFor(() => {
      expect(screen.getByText("Score: -0.880")).toBeInTheDocument();
      expect(screen.getByText(/crushed, shattered/)).toBeInTheDocument();
    });
  });
});
