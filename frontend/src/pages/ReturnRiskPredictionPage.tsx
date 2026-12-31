import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BrainCircuit, Sparkles } from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { DataTable } from "../components/ui/DataTable";
import type { ColumnDef } from "../components/ui/DataTable";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import type { SingleRiskPrediction } from "../types/api";
import { formatNumber, formatPct, humanizeCode } from "../utils/format";

export function ReturnRiskPredictionPage() {
  const { hasPermission } = useAuth();
  const { options } = useGlobalFilters();
  const [rankingTab, setRankingTab] = useState<"orders" | "products">("orders");
  const [training, setTraining] = useState(false);
  const [trainBanner, setTrainBanner] = useState<string | null>(null);

  // Simulator state
  const [productId, setProductId] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [deliveryDays, setDeliveryDays] = useState(4);
  const [carrier, setCarrier] = useState("FastShip");
  const [channel, setChannel] = useState("web_store");
  const [simLoading, setSimLoading] = useState(false);
  const [simResult, setSimResult] = useState<SingleRiskPrediction | null>(null);
  const [simError, setSimError] = useState<string | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.ml.predictions(25),
    []
  );

  const effectiveProductId =
    productId ||
    options?.products[0]?.value ||
    data?.product_risk_rankings[0]?.product_id ||
    "";

  useEffect(() => {
    if (!productId && effectiveProductId) {
      setProductId(effectiveProductId);
    }
  }, [productId, effectiveProductId]);

  const handleTrain = async () => {
    setTraining(true);
    setTrainBanner(null);
    try {
      const meta = await apiClient.ml.train();
      setTrainBanner(
        `Retrained 4 models cleanly — winner: ${humanizeCode(meta.selected_model)} (${meta.model_version})`
      );
      reload();
    } catch (err: unknown) {
      setTrainBanner(err instanceof ApiError ? err.message : "Model retraining failed");
    } finally {
      setTraining(false);
    }
  };

  const handleSimulate = async (e: FormEvent) => {
    e.preventDefault();
    if (!effectiveProductId) return;
    setSimLoading(true);
    setSimError(null);
    try {
      const res = await apiClient.ml.predict({
        product_id: effectiveProductId,
        order_quantity: quantity,
        delivery_duration_days: deliveryDays,
        shipping_carrier: carrier,
        sales_channel: channel,
        persist: false,
      });
      setSimResult(res);
    } catch (err: unknown) {
      setSimError(err instanceof ApiError ? err.message : "Inference failed");
    } finally {
      setSimLoading(false);
    }
  };

  const meta = data?.model_metadata;
  const topBenchmark = meta?.benchmarks[0];

  const rows: SingleRiskPrediction[] = data
    ? rankingTab === "orders"
      ? data.order_risk_rankings
      : data.product_risk_rankings
    : [];

  const cols: ColumnDef<SingleRiskPrediction>[] = [
    {
      key: "entity",
      header: rankingTab === "orders" ? "Order Number" : "SKU / Product",
      render: (r) => (
        <div>
          <p className="font-mono font-medium text-slate-900">
            {r.order_number ?? r.sku ?? r.entity_id.slice(0, 8)}
          </p>
          {r.product_name && <p className="text-[11px] text-slate-500">{r.product_name}</p>}
        </div>
      ),
    },
    {
      key: "prob",
      header: "Return Probability",
      align: "right",
      sortValue: (r) => r.predicted_probability,
      render: (r) => (
        <span className="font-semibold text-slate-900">
          {formatPct(r.predicted_probability * 100)}
        </span>
      ),
    },
    {
      key: "ci",
      header: "Confidence Interval",
      align: "right",
      render: (r) =>
        `${(r.confidence_interval[0] * 100).toFixed(1)}% – ${(
          r.confidence_interval[1] * 100
        ).toFixed(1)}%`,
    },
    {
      key: "risk",
      header: "Risk Tier",
      sortValue: (r) => r.risk_category,
      render: (r) => <StatusBadge value={r.risk_category} />,
    },
    {
      key: "drivers",
      header: "Top Risk Driver",
      render: (r) =>
        r.contributing_factors[0]
          ? `${r.contributing_factors[0].label} (${
              r.contributing_factors[0].probability_impact >= 0 ? "+" : ""
            }${(r.contributing_factors[0].probability_impact * 100).toFixed(1)}%)`
          : "Baseline",
    },
  ];

  return (
    <AppShell
      title="Return Risk Prediction"
      subtitle="Multi-model return probability classifier, validation benchmark, and live order simulator"
      actions={
        hasPermission("ml:run") ? (
          <button
            type="button"
            disabled={training}
            onClick={() => void handleTrain()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800 disabled:opacity-50"
          >
            <BrainCircuit className="w-3.5 h-3.5" />
            {training ? "Training 4 Models..." : "Retrain & Benchmark"}
          </button>
        ) : undefined
      }
    >
      {trainBanner && (
        <div className="mb-4 text-xs font-medium text-blue-900 bg-blue-50 border border-blue-200 rounded-lg px-4 py-2.5">
          {trainBanner}
        </div>
      )}

      {loading && <PageLoadingState label="Scoring catalog & order risk predictions..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && meta && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <KpiCard
              label="Selected Model"
              value={humanizeCode(meta.selected_model)}
              hint={meta.model_version}
              tone="blue"
            />
            <KpiCard
              label="Validation ROC-AUC"
              value={topBenchmark ? topBenchmark.roc_auc.toFixed(3) : "—"}
              hint={`PR-AUC: ${topBenchmark ? topBenchmark.pr_auc.toFixed(3) : "—"}`}
              tone="emerald"
            />
            <KpiCard
              label="F1 / Brier Score"
              value={topBenchmark ? topBenchmark.f1.toFixed(3) : "—"}
              hint={`Brier: ${topBenchmark ? topBenchmark.brier_score.toFixed(3) : "—"}`}
            />
            <KpiCard
              label="Train / Val Split"
              value={`${formatNumber(meta.train_samples)} / ${formatNumber(meta.validation_samples)}`}
              hint={`Uncertainty ±${(meta.uncertainty_halfwidth * 100).toFixed(1)}%`}
            />
            <KpiCard
              label="High-Risk Orders"
              value={formatNumber(
                data.order_risk_rankings.filter((r) => r.risk_category === "high").length
              )}
              tone="rose"
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="4-Classifier Validation Benchmark"
              subtitle="Logistic Regression vs Random Forest vs Gradient Boosting vs XGBoost"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={meta.benchmarks}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="model_name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="roc_auc" name="ROC-AUC" fill="#1d4ed8" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="pr_auc" name="PR-AUC" fill="#0d9488" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="f1" name="F1" fill="#d97706" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Interactive Order Return Risk Simulator"
              subtitle="Predict return likelihood and contributing drivers before shipment"
            >
              <form onSubmit={handleSimulate} className="space-y-3 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label htmlFor="sim-prod" className="block text-[11px] font-medium text-slate-500 mb-1">
                      Product SKU
                    </label>
                    <select
                      id="sim-prod"
                      value={effectiveProductId}
                      onChange={(e) => setProductId(e.target.value)}
                      className="w-full h-8 px-2 border border-slate-200 rounded bg-white"
                      required
                    >
                      {(options?.products.length
                        ? options.products
                        : data.product_risk_rankings.map((p) => ({
                            value: p.product_id,
                            label: `${p.sku ?? ""} ${p.product_name ?? ""}`,
                          }))
                      ).map((p) => (
                        <option key={p.value} value={p.value}>
                          {p.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="sim-carrier" className="block text-[11px] font-medium text-slate-500 mb-1">
                      Shipping Carrier
                    </label>
                    <select
                      id="sim-carrier"
                      value={carrier}
                      onChange={(e) => setCarrier(e.target.value)}
                      className="w-full h-8 px-2 border border-slate-200 rounded bg-white"
                    >
                      <option value="FastShip">FastShip</option>
                      <option value="PrimeAir">PrimeAir</option>
                      <option value="EcoFreight">EcoFreight</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="sim-qty" className="block text-[11px] font-medium text-slate-500 mb-1">
                      Order Quantity
                    </label>
                    <input
                      id="sim-qty"
                      type="number"
                      min={1}
                      max={20}
                      value={quantity}
                      onChange={(e) => setQuantity(Number(e.target.value))}
                      className="w-full h-8 px-2 border border-slate-200 rounded"
                    />
                  </div>
                  <div>
                    <label htmlFor="sim-days" className="block text-[11px] font-medium text-slate-500 mb-1">
                      Delivery Duration (Days)
                    </label>
                    <input
                      id="sim-days"
                      type="number"
                      min={1}
                      max={30}
                      value={deliveryDays}
                      onChange={(e) => setDeliveryDays(Number(e.target.value))}
                      className="w-full h-8 px-2 border border-slate-200 rounded"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2">
                  <select
                    aria-label="Sales Channel"
                    value={channel}
                    onChange={(e) => setChannel(e.target.value)}
                    className="h-8 px-2 border border-slate-200 rounded bg-white"
                  >
                    <option value="web_store">Web Store</option>
                    <option value="mobile_app">Mobile App</option>
                    <option value="marketplace">Marketplace</option>
                  </select>
                  <button
                    type="submit"
                    disabled={simLoading || !effectiveProductId}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-slate-900 hover:bg-blue-700 text-white font-medium disabled:opacity-50"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {simLoading ? "Scoring..." : "Predict Return Risk"}
                  </button>
                </div>

                {simError && <p className="text-rose-700">{simError}</p>}

                {simResult && (
                  <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-2">
                    <div className="flex items-center justify-between">
                      <div>
                        <span className="text-slate-500">Predicted Return Probability: </span>
                        <span className="text-sm font-bold text-slate-900 tabular-nums">
                          {formatPct(simResult.predicted_probability * 100)}
                        </span>
                      </div>
                      <StatusBadge value={simResult.risk_category} />
                    </div>
                    <p className="text-[11px] text-slate-500">
                      CI Band: {(simResult.confidence_interval[0] * 100).toFixed(1)}% –{" "}
                      {(simResult.confidence_interval[1] * 100).toFixed(1)}%
                    </p>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {simResult.contributing_factors.slice(0, 4).map((f) => (
                        <span
                          key={f.feature}
                          className="px-2 py-0.5 rounded border border-slate-200 bg-white text-[11px]"
                        >
                          {f.label}: {f.probability_impact >= 0 ? "+" : ""}
                          {(f.probability_impact * 100).toFixed(1)}%
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </form>
            </ChartCard>
          </div>

          <div className="space-y-3">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setRankingTab("orders")}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                  rankingTab === "orders"
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                Recent Order Risk Rankings ({data.order_risk_rankings.length})
              </button>
              <button
                type="button"
                onClick={() => setRankingTab("products")}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                  rankingTab === "products"
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                Catalog SKU Risk Rankings ({data.product_risk_rankings.length})
              </button>
            </div>

            <DataTable
              rows={rows}
              columns={cols}
              keyExtractor={(r) => `${r.entity_type}-${r.entity_id}`}
              searchFilter={(r, q) =>
                (r.order_number ?? "").toLowerCase().includes(q) ||
                (r.sku ?? "").toLowerCase().includes(q) ||
                (r.product_name ?? "").toLowerCase().includes(q)
              }
              searchPlaceholder="Filter predictions by order number or SKU..."
            />
          </div>
        </div>
      )}
    </AppShell>
  );
}
