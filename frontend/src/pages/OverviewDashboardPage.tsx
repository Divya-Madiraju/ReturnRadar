import {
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
import { RefreshCw } from "lucide-react";
import { apiClient } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import { formatCurrency, formatNumber, formatPct } from "../utils/format";

export function OverviewDashboardPage() {
  const { filters } = useGlobalFilters();
  const filterKey = JSON.stringify(filters);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.dashboard.overview(filters),
    [filterKey]
  );

  const finChartData = data
    ? [
        { metric: "Returned Value", amount: data.charts.financial_impact.gross_returned_value },
        { metric: "Refund Payouts", amount: data.charts.financial_impact.refund_expenditure },
        { metric: "Recovered Stock", amount: data.charts.financial_impact.recoverable_inventory_value },
        { metric: "Processing Cost", amount: data.charts.financial_impact.processing_cost },
        { metric: "Net Impact", amount: data.charts.financial_impact.net_economic_impact },
      ]
    : [];

  return (
    <AppShell
      title="Overview Dashboard"
      subtitle="Centralized live return intelligence KPIs, forecasts, and financial exposure"
      showFilterBar
      actions={
        <button
          type="button"
          onClick={reload}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      }
    >
      {loading && <PageLoadingState label="Loading live dashboard telemetry..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          {/* All 10 Required Main BI KPIs */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            <KpiCard
              label="Total Orders"
              value={formatNumber(data.kpis.total_orders)}
              tone="blue"
            />
            <KpiCard
              label="Returned Orders"
              value={formatNumber(data.kpis.total_returned_orders)}
              tone="amber"
            />
            <KpiCard
              label="Returned Products"
              value={formatNumber(data.kpis.total_returned_products)}
            />
            <KpiCard
              label="Overall Return Rate"
              value={formatPct(data.kpis.overall_return_rate_pct)}
              tone={data.kpis.overall_return_rate_pct >= 18 ? "rose" : "emerald"}
            />
            <KpiCard
              label="Refund Expenditure"
              value={formatCurrency(data.kpis.refund_expenditure)}
              tone="rose"
            />
            <KpiCard
              label="Avg Processing Time"
              value={`${formatNumber(data.kpis.avg_processing_time_hours, 1)} hrs`}
            />
            <KpiCard
              label="Most Returned Category"
              value={data.kpis.most_returned_category}
            />
            <KpiCard
              label="Highest-Return Product"
              value={data.kpis.highest_return_product}
              tone="amber"
            />
            <KpiCard
              label="Most Common Reason"
              value={data.kpis.most_common_return_reason}
            />
            <KpiCard
              label="Predicted Returns (30d)"
              value={formatNumber(data.kpis.predicted_return_volume_30d, 1)}
              hint="Time-series model forecast"
              tone="blue"
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="Return Rate & Volume Trend"
              subtitle="Monthly return rate (%) vs returned unit volume"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={data.charts.return_rate_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar
                      yAxisId="left"
                      dataKey="returned_units"
                      name="Returned Units"
                      fill="#1d4ed8"
                      radius={[3, 3, 0, 0]}
                    />
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="return_rate_pct"
                      name="Return Rate (%)"
                      stroke="#d97706"
                      strokeWidth={2}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Actual vs Predicted Return Volume"
              subtitle="Historical fitted demand and short-horizon forecast"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={data.charts.actual_vs_predicted}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line
                      type="monotone"
                      dataKey="actual_returns"
                      name="Actual"
                      stroke="#0f172a"
                      strokeWidth={2}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted_returns"
                      name="Predicted"
                      stroke="#0d9488"
                      strokeWidth={2}
                      strokeDasharray="4 4"
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Return Reason Distribution"
              subtitle="Top drivers ranked by returned unit volume"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.charts.reason_distribution.slice(0, 8)}
                    layout="vertical"
                    margin={{ left: 30 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="reason_name" width={130} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Units" fill="#2563eb" radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Financial Economic Impact Breakdown"
              subtitle="Separates gross returned value and refunds from inventory recovery"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={finChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    <Bar dataKey="amount" name="USD ($)" fill="#0f766e" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="Highest-Return Products"
              subtitle="SKUs requiring root-cause or vendor inspection"
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                      <th className="py-2 pr-3">SKU</th>
                      <th className="py-2 pr-3">Product</th>
                      <th className="py-2 pr-3 text-right">Returned</th>
                      <th className="py-2 pr-3 text-right">Rate</th>
                      <th className="py-2 text-right">Net Impact</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.charts.product_comparison.slice(0, 6).map((p) => (
                      <tr key={p.product_id}>
                        <td className="py-2 pr-3 font-mono text-slate-700">{p.sku}</td>
                        <td className="py-2 pr-3 text-slate-900 font-medium">{p.name}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{p.returned_units}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatPct(p.return_rate_pct)}</td>
                        <td className="py-2 text-right tabular-nums">{formatCurrency(p.net_return_loss)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>

            <ChartCard
              title="Supplier Quality Snapshot"
              subtitle="Performance tiers across active vendors"
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                      <th className="py-2 pr-3">Supplier</th>
                      <th className="py-2 pr-3 text-right">Return Rate</th>
                      <th className="py-2 pr-3 text-right">Defects</th>
                      <th className="py-2 pr-3 text-right">Score</th>
                      <th className="py-2">Tier</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.charts.supplier_performance.map((s) => (
                      <tr key={s.supplier_id}>
                        <td className="py-2 pr-3 font-medium text-slate-900">{s.name}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatPct(s.return_rate_pct)}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{s.defect_count}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{s.performance_score}</td>
                        <td className="py-2">
                          <StatusBadge value={s.status_tier} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>
          </div>
        </div>
      )}
    </AppShell>
  );
}
