import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearAuthSession, saveAuthSession } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { GlobalFilterProvider } from "../context/FilterContext";
import { ReturnRiskPredictionPage } from "./ReturnRiskPredictionPage";

describe("ReturnRiskPredictionPage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("displays ML model benchmarks and runs live risk prediction simulator", async () => {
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
        if (url.includes("/api/v1/ml/predict") && init?.method === "POST") {
          return new Response(
            JSON.stringify({
              entity_type: "simulation",
              entity_id: "sim-1",
              product_id: "p1",
              model_name: "xgboost",
              model_version: "v1-2026",
              predicted_probability: 0.425,
              risk_category: "high",
              confidence_interval: [0.35, 0.5],
              contributing_factors: [
                {
                  feature: "delivery_duration_days",
                  label: "Delivery duration (days)",
                  probability_impact: 0.082,
                  direction: "increases_risk",
                },
              ],
              predicted_at: "2026-12-30T10:00:00Z",
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/ml/predictions")) {
          return new Response(
            JSON.stringify({
              model_metadata: {
                selected_model: "xgboost",
                model_version: "v1-2026",
                trained_at: "2026-12-30T09:00:00Z",
                train_samples: 600,
                validation_samples: 150,
                positive_rate_train: 0.19,
                positive_rate_val: 0.21,
                uncertainty_halfwidth: 0.075,
                benchmarks: [
                  {
                    model_name: "xgboost",
                    roc_auc: 0.812,
                    pr_auc: 0.642,
                    f1: 0.61,
                    precision: 0.64,
                    recall: 0.58,
                    accuracy: 0.82,
                    brier_score: 0.135,
                  },
                ],
                feature_importance: [{ feature: "product_prior_return_rate", importance: 0.34 }],
              },
              product_risk_rankings: [
                {
                  entity_type: "product",
                  entity_id: "p1",
                  product_id: "p1",
                  sku: "VT-ANC-11",
                  product_name: "Apex Headphones",
                  model_name: "xgboost",
                  model_version: "v1-2026",
                  predicted_probability: 0.39,
                  risk_category: "high",
                  confidence_interval: [0.31, 0.47],
                  contributing_factors: [],
                  predicted_at: "2026-12-30T09:00:00Z",
                },
              ],
              order_risk_rankings: [
                {
                  entity_type: "order",
                  entity_id: "o1",
                  product_id: "p1",
                  order_number: "ORD-RISK-901",
                  model_name: "xgboost",
                  model_version: "v1-2026",
                  predicted_probability: 0.38,
                  risk_category: "high",
                  confidence_interval: [0.3, 0.46],
                  contributing_factors: [
                    {
                      feature: "product_prior_return_rate",
                      label: "Historical SKU return rate",
                      probability_impact: 0.11,
                      direction: "increases_risk",
                    },
                  ],
                  predicted_at: "2026-12-30T09:00:00Z",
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
            products: [{ value: "p1", label: "VT-ANC-11 Apex Headphones" }],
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
            <ReturnRiskPredictionPage />
          </GlobalFilterProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("0.812")).toBeInTheDocument();
      expect(screen.getByText("ORD-RISK-901")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Predict Return Risk" }));
    await waitFor(() => {
      expect(screen.getByText("42.5%")).toBeInTheDocument();
      expect(screen.getByText(/Delivery duration \(days\)/)).toBeInTheDocument();
    });
  });
});
