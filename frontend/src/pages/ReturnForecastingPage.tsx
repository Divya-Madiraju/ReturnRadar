import { useState } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Play } from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { useAuth } from "../context/AuthContext";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import { formatNumber, formatPct } from "../utils/format";

export function ReturnForecastingPage() {
  const { hasPermission } = useAuth();
  const { options } = useGlobalFilters();
  const [granularity, setGranularity] = useState<"daily" | "weekly" | "monthly">("weekly");
  const [horizon, setHorizon] = useState(8);
  const [scopeType, setScopeType] = useState<"global" | "category" | "product">("global");
  const [scopeId, setScopeId] = useState("all");
  const [running, setRunning] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  const effectiveScopeId = scopeType === "global" ? "all" : scopeId || "all";

  const { data, loading, error, reload } = useAsyncData(
    () =>
      apiClient.forecasting.get({
        granularity,
        horizon,
        scope_type: scopeType === "global" || effectiveScopeId !== "all" ? scopeType : "global",
        scope_id: scopeType === "global" ? "all" : effectiveScopeId,
      }),
    [granularity, horizon, scopeType, effectiveScopeId]
  );

  const handleRunPersist = async () => {
    setRunning(true);
    setBanner(null);
    try {
      await apiClient.forecasting.run(horizon);
      setBanner(`Persisted daily, weekly, and monthly forecasts (horizon=${horizon}).`);
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Failed to run forecasts");
    } finally {
      setRunning(false);
    }
  };

  return (
    <AppShell
      title="Return Forecasting"
      subtitle="Holt-Winters & Seasonal Ridge time-series forecasting with backtest accuracy bounds"
      actions={
        hasPermission("ml:run") ? (
          <button
            type="button"
            disabled={running}
            onClick={() => void handleRunPersist()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? "Running Forecast..." : "Persist Forecasts"}
          </button>
        ) : undefined
      }
    >
      <div className="space-y-5">
        <div className="bg-white border border-slate-200 rounded-lg p-3.5 flex flex-wrap items-end gap-4 shadow-sm text-xs">
          <div>
            <label htmlFor="fc-gran" className="block text-[11px] font-medium text-slate-500 mb-1">
              Granularity
            </label>
            <select
              id="fc-gran"
              value={granularity}
              onChange={(e) => setGranularity(e.target.value as "daily" | "weekly" | "monthly")}
              className="h-8 px-2.5 border border-slate-200 rounded bg-white"
            >
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
            </select>
          </div>

          <div>
            <label htmlFor="fc-hor" className="block text-[11px] font-medium text-slate-500 mb-1">
              Horizon Periods
            </label>
            <select
              id="fc-hor"
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="h-8 px-2.5 border border-slate-200 rounded bg-white"
            >
              <option value={4}>4 periods</option>
              <option value={8}>8 periods</option>
              <option value={12}>12 periods</option>
            </select>
          </div>

          <div>
            <label htmlFor="fc-scope" className="block text-[11px] font-medium text-slate-500 mb-1">
              Scope Level
            </label>
            <select
              id="fc-scope"
              value={scopeType}
              onChange={(e) => {
                const next = e.target.value as "global" | "category" | "product";
                setScopeType(next);
                if (next === "category" && options?.categories[0]) {
                  setScopeId(options.categories[0].value);
                } else if (next === "product" && options?.products[0]) {
                  setScopeId(options.products[0].value);
                } else {
                  setScopeId("all");
                }
              }}
              className="h-8 px-2.5 border border-slate-200 rounded bg-white"
            >
              <option value="global">Global Portfolio</option>
              <option value="category">By Category</option>
              <option value="product">By Product SKU</option>
            </select>
          </div>

          {scopeType === "category" && (
            <div>
              <label htmlFor="fc-cat-id" className="block text-[11px] font-medium text-slate-500 mb-1">
                Category
              </label>
              <select
                id="fc-cat-id"
                value={scopeId}
                onChange={(e) => setScopeId(e.target.value)}
                className="h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                {options?.categories.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          {scopeType === "product" && (
            <div>
              <label htmlFor="fc-prod-id" className="block text-[11px] font-medium text-slate-500 mb-1">
                Product SKU
              </label>
              <select
                id="fc-prod-id"
                value={scopeId}
                onChange={(e) => setScopeId(e.target.value)}
                className="h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                {options?.products.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          {banner && (
            <span className="text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded">
              {banner}
            </span>
          )}
        </div>

        {loading && <PageLoadingState label="Generating time-series return forecast..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
              <KpiCard label="Forecast Model" value={data.model_name} tone="blue" />
              <KpiCard
                label="Predicted Horizon Total"
                value={formatNumber(data.predicted_horizon_total, 1)}
                hint={`${horizon} ${granularity} periods`}
                tone="amber"
              />
              <KpiCard label="Backtest MAE" value={formatNumber(data.metrics.mae, 2)} />
              <KpiCard label="Backtest RMSE" value={formatNumber(data.metrics.rmse, 2)} />
              <KpiCard label="Holdout sMAPE" value={formatPct(data.metrics.smape_pct, 1)} tone="emerald" />
            </div>

            <ChartCard
              title="Actual vs Predicted Return Trajectory"
              subtitle="Historical actual units compared with fitted values and prediction confidence bands"
            >
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={data.actual_vs_predicted}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Area
                      type="monotone"
                      dataKey="upper_bound"
                      name="Upper 90% Band"
                      fill="#dbeafe"
                      stroke="none"
                    />
                    <Line
                      type="monotone"
                      dataKey="actual_returns"
                      name="Actual Returns"
                      stroke="#0f172a"
                      strokeWidth={2}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted_returns"
                      name="Predicted Returns"
                      stroke="#1d4ed8"
                      strokeWidth={2}
                      strokeDasharray="4 4"
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
              {data.category_forecasts && data.category_forecasts.length > 0 && (
                <ChartCard
                  title="Category-Wise Predicted Return Volume"
                  subtitle="Next horizon total units predicted per product category"
                >
                  <div className="h-60 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.category_forecasts}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar
                          dataKey="predicted_horizon_total"
                          name="Predicted Units"
                          fill="#0f766e"
                          radius={[3, 3, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
              )}

              <ChartCard
                title="Upcoming Horizon Forecast Schedule"
                subtitle="Period-by-period predicted return volume & bounds"
              >
                <div className="overflow-x-auto max-h-60 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                        <th className="py-2 pr-3">Period Date</th>
                        <th className="py-2 pr-3 text-right">Predicted Units</th>
                        <th className="py-2 pr-3 text-right">Lower Bound</th>
                        <th className="py-2 text-right">Upper Bound</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 tabular-nums">
                      {data.forecast.map((pt) => (
                        <tr key={pt.date}>
                          <td className="py-2 pr-3 font-mono text-slate-800">{pt.date}</td>
                          <td className="py-2 pr-3 text-right font-semibold text-blue-700">
                            {pt.predicted_returns}
                          </td>
                          <td className="py-2 pr-3 text-right text-slate-500">{pt.lower_bound}</td>
                          <td className="py-2 text-right text-slate-500">{pt.upper_bound}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </ChartCard>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
