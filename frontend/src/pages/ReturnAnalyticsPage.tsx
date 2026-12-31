import { useState } from "react";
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
import { apiClient } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { DataTable } from "../components/ui/DataTable";
import type { ColumnDef } from "../components/ui/DataTable";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import { formatCurrency, formatNumber, formatPct, humanizeCode } from "../utils/format";

export function ReturnAnalyticsPage() {
  const { filters } = useGlobalFilters();
  const [granularity, setGranularity] = useState<"daily" | "weekly" | "monthly">("monthly");
  const filterKey = JSON.stringify(filters);

  const { data, loading, error, reload } = useAsyncData(
    async () => {
      const [reasons, trends] = await Promise.all([
        apiClient.analytics.reasons(filters),
        apiClient.analytics.trends(granularity, filters),
      ]);
      return { reasons, trends };
    },
    [filterKey, granularity]
  );

  type SurgeRow = NonNullable<typeof data>["reasons"]["recurring_issues"][number];
  const surgeCols: ColumnDef<SurgeRow>[] = [
    {
      key: "reason",
      header: "Return Reason",
      render: (r) => <span className="font-medium text-slate-900">{r.reason_name}</span>,
    },
    {
      key: "owner",
      header: "Owner Domain",
      render: (r) => humanizeCode(r.owner_domain),
    },
    {
      key: "share",
      header: "Share",
      align: "right",
      sortValue: (r) => r.share_pct,
      render: (r) => formatPct(r.share_pct),
    },
    {
      key: "recent",
      header: "Last 30d",
      align: "right",
      sortValue: (r) => r.recent_30d_count,
      render: (r) => formatNumber(r.recent_30d_count),
    },
    {
      key: "prior",
      header: "Prior 30d",
      align: "right",
      render: (r) => formatNumber(r.prior_30d_count),
    },
    {
      key: "growth",
      header: "Trend Delta",
      align: "right",
      sortValue: (r) => r.growth_pct,
      render: (r) => (
        <StatusBadge
          value={r.growth_pct >= 25 ? "critical" : r.growth_pct > 0 ? "warning" : "healthy"}
          label={`${r.growth_pct > 0 ? "+" : ""}${r.growth_pct}%`}
        />
      ),
    },
  ];

  return (
    <AppShell
      title="Return Analytics"
      subtitle="Return reason taxonomy, preventable share, temporal trends, and seasonality"
      showFilterBar
      actions={
        <div className="inline-flex rounded-md border border-slate-200 bg-white overflow-hidden">
          {(["daily", "weekly", "monthly"] as const).map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => setGranularity(g)}
              className={`px-2.5 py-1 text-xs font-medium capitalize ${
                granularity === g ? "bg-blue-700 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {g}
            </button>
          ))}
        </div>
      }
    >
      {loading && <PageLoadingState label="Computing reason & trend analytics..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <KpiCard
              label="Total Returned Units"
              value={formatNumber(data.reasons.total_returned_units)}
              tone="blue"
            />
            <KpiCard
              label="Preventable Returns"
              value={formatNumber(data.reasons.preventable_units)}
              hint={`${formatPct(data.reasons.preventable_share_pct)} of volume`}
              tone="amber"
            />
            <KpiCard
              label="30d Rate vs Prior 30d"
              value={formatPct(data.trends.period_comparison.current_30d_return_rate_pct)}
              hint={`Delta: ${data.trends.period_comparison.rate_delta_pct >= 0 ? "+" : ""}${data.trends.period_comparison.rate_delta_pct} pts`}
              tone={data.trends.period_comparison.rate_delta_pct > 0 ? "rose" : "emerald"}
            />
            <KpiCard
              label="Holiday Peak Returns (Nov-Dec)"
              value={formatNumber(data.trends.festival_comparison.peak_holiday_months_returns)}
            />
            <KpiCard
              label="Early Launch Cohort (<=60d)"
              value={formatNumber(data.trends.launch_cohort_analysis.first_60_days_returns)}
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title={`Return Rate & Volume (${humanizeCode(granularity)})`}
              subtitle="Sold vs returned unit trajectory with return rate %"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={data.trends.series}>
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
                      name="Rate (%)"
                      stroke="#d97706"
                      strokeWidth={2}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Reason Frequency & Value"
              subtitle="14-category taxonomy ordered by returned unit count"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.reasons.distribution.slice(0, 10)}
                    layout="vertical"
                    margin={{ left: 30 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="reason_name" width={140} tick={{ fontSize: 11 }} />
                    <Tooltip
                      formatter={(val, name) =>
                        name === "Value ($)" ? formatCurrency(Number(val)) : val
                      }
                    />
                    <Bar dataKey="count" name="Units" fill="#0f766e" radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="Day-of-Week Seasonality"
              subtitle="Return claim submission distribution across weekdays"
            >
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.trends.weekday_seasonality}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="returned_units" name="Returned Units" fill="#334155" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Category-Wise Dominant Reasons"
              subtitle="Primary return driver inside each category"
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Top Return Reason</th>
                      <th className="py-2 pr-3 text-right">Reason Hits</th>
                      <th className="py-2 text-right">Total Returns</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.reasons.category_breakdown.map((c) => (
                      <tr key={c.category}>
                        <td className="py-2 pr-3 font-medium text-slate-900">{c.category}</td>
                        <td className="py-2 pr-3 text-slate-700">{c.top_reason}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{c.top_reason_count}</td>
                        <td className="py-2 text-right tabular-nums font-medium">
                          {c.total_returned_units}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>
          </div>

          <div>
            <h2 className="text-sm font-semibold text-slate-900 mb-2">
              Recurring & Surging Return Issues
            </h2>
            <DataTable
              rows={data.reasons.recurring_issues}
              columns={surgeCols}
              keyExtractor={(r) => r.reason_code}
            />
          </div>
        </div>
      )}
    </AppShell>
  );
}
