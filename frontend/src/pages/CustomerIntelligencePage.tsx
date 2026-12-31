import { useState } from "react";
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
import { ShieldCheck } from "lucide-react";
import { apiClient } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { DataTable } from "../components/ui/DataTable";
import type { ColumnDef } from "../components/ui/DataTable";
import { DetailDrawer } from "../components/ui/DetailDrawer";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import type { CustomerHistoryResponse, CustomerIntelligenceRow } from "../types/api";
import { formatCurrency, formatDateTime, formatNumber, formatPct, humanizeCode } from "../utils/format";

export function CustomerIntelligencePage() {
  const { filters } = useGlobalFilters();
  const filterKey = JSON.stringify(filters);
  const [viewMode, setViewMode] = useState<"all" | "repeat">("all");
  const [selected, setSelected] = useState<CustomerIntelligenceRow | null>(null);
  const [history, setHistory] = useState<CustomerHistoryResponse | null>(null);
  const [histLoading, setHistLoading] = useState(false);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.analytics.customers(filters),
    [filterKey]
  );

  const openCustomerDrawer = async (row: CustomerIntelligenceRow) => {
    setSelected(row);
    setHistory(null);
    setHistLoading(true);
    try {
      const res = await apiClient.analytics.customerDetail(row.customer_id);
      setHistory(res);
    } finally {
      setHistLoading(false);
    }
  };

  const rows = data ? (viewMode === "repeat" ? data.repeat_returners : data.customers) : [];
  const totalNetClv = data
    ? data.segmentation.reduce((acc, s) => acc + s.net_clv_total, 0)
    : 0;

  const columns: ColumnDef<CustomerIntelligenceRow>[] = [
    {
      key: "name",
      header: "Customer",
      sortValue: (r) => r.full_name,
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.full_name}</p>
          <p className="text-[11px] font-mono text-slate-500">{r.email}</p>
        </div>
      ),
    },
    {
      key: "segment",
      header: "Segment",
      sortValue: (r) => r.segment,
      render: (r) => <span className="capitalize">{humanizeCode(r.segment)}</span>,
    },
    {
      key: "orders_returns",
      header: "Returns / Orders",
      align: "right",
      sortValue: (r) => r.total_returns,
      render: (r) => `${r.total_returns} / ${r.total_orders}`,
    },
    {
      key: "rate",
      header: "Return Rate",
      align: "right",
      sortValue: (r) => r.return_rate_pct,
      render: (r) => formatPct(r.return_rate_pct),
    },
    {
      key: "net_clv",
      header: "Net CLV",
      align: "right",
      sortValue: (r) => r.net_clv,
      render: (r) => formatCurrency(r.net_clv),
    },
    {
      key: "satisfaction",
      header: "Satisfaction",
      align: "right",
      sortValue: (r) => r.satisfaction_indicator,
      render: (r) => `${r.satisfaction_indicator.toFixed(1)} / 5`,
    },
    {
      key: "indicator",
      header: "Advisory Indicator",
      render: (r) => (
        <StatusBadge
          value={r.risk_indicator_level}
          label={humanizeCode(r.risk_indicator_level)}
        />
      ),
    },
  ];

  return (
    <AppShell
      title="Customer Intelligence"
      subtitle="Cohort return behavior, CLV impact, repeat return patterns, and advisory risk context"
      showFilterBar
    >
      <div className="mb-4 bg-blue-50 border border-blue-200 rounded-lg px-4 py-2.5 flex items-center gap-2.5 text-xs text-blue-900">
        <ShieldCheck className="w-4 h-4 text-blue-700 shrink-0" />
        <span>
          Explainable Advisory Mode: customer indicators surface patterns for human review only and
          never trigger automated account blocks or penalties. Contact PII respects RBAC policy.
        </span>
      </div>

      {loading && <PageLoadingState label="Analyzing customer cohorts..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <KpiCard
              label="Active Customers"
              value={formatNumber(data.summary.active_customers)}
              tone="blue"
            />
            <KpiCard
              label="Repeat Returners (2+ RMAs)"
              value={formatNumber(data.summary.repeat_returner_count)}
              tone="amber"
            />
            <KpiCard
              label="Review Recommended"
              value={formatNumber(data.summary.review_recommended_count)}
              tone="rose"
            />
            <KpiCard
              label="Aggregate Net CLV"
              value={formatCurrency(totalNetClv)}
              tone="emerald"
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="Segment Return Rate (%)"
              subtitle="Behavioral cohorts segmented by purchase vs return frequency"
            >
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.segmentation}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="segment" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="return_rate_pct" name="Return Rate (%)" fill="#1d4ed8" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Net CLV vs Returned Value by Segment"
              subtitle="Retention value preserved after adjusting for return outflows"
            >
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.segmentation}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="segment" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => formatCurrency(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="net_clv_total" name="Net CLV" fill="#0d9488" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="returned_value" name="Returned Value" fill="#d97706" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="space-y-3">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setViewMode("all")}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                  viewMode === "all"
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                All Customers ({data.customers.length})
              </button>
              <button
                type="button"
                onClick={() => setViewMode("repeat")}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                  viewMode === "repeat"
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                Repeat Returners ({data.repeat_returners.length})
              </button>
            </div>

            <DataTable
              rows={rows}
              columns={columns}
              keyExtractor={(r) => r.customer_id}
              onRowClick={(r) => void openCustomerDrawer(r)}
              searchFilter={(r, q) =>
                r.full_name.toLowerCase().includes(q) ||
                r.email.toLowerCase().includes(q) ||
                r.segment.toLowerCase().includes(q)
              }
              searchPlaceholder="Search customer name, email, or segment..."
            />
          </div>
        </div>
      )}

      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.full_name ?? "Customer Profile"}
        subtitle={selected ? `${selected.external_ref} · ${selected.region}` : undefined}
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 border border-slate-200 rounded-lg p-3">
              <div>
                <p className="text-slate-500">Email (RBAC Policy)</p>
                <p className="font-mono font-medium text-slate-900 mt-0.5">{selected.email}</p>
              </div>
              <div>
                <p className="text-slate-500">Top Return Reason</p>
                <p className="font-medium text-slate-900 mt-0.5">{selected.top_return_reason}</p>
              </div>
              <div>
                <p className="text-slate-500">Gross CLV / Returned</p>
                <p className="font-medium text-slate-900 mt-0.5 tabular-nums">
                  {formatCurrency(selected.gross_clv)} / {formatCurrency(selected.returned_value)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Net CLV</p>
                <p className="font-semibold text-emerald-700 mt-0.5 tabular-nums">
                  {formatCurrency(selected.net_clv)}
                </p>
              </div>
            </div>

            {selected.explainable_indicators.length > 0 && (
              <div className="border border-amber-200 bg-amber-50 rounded-lg p-3">
                <p className="font-semibold text-amber-900 mb-1">Explainable Advisory Signals</p>
                <ul className="list-disc pl-4 space-y-1 text-amber-900">
                  {selected.explainable_indicators.map((ind, i) => (
                    <li key={i}>{ind}</li>
                  ))}
                </ul>
              </div>
            )}

            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Customer Return History</h3>
              {histLoading && <PageLoadingState label="Loading history..." />}
              {!histLoading && history && (
                <div className="border border-slate-200 rounded divide-y divide-slate-100">
                  {history.return_history.length === 0 ? (
                    <p className="p-3 text-slate-500">No returns filed.</p>
                  ) : (
                    history.return_history.map((h, i) => (
                      <div key={`${h.return_number}-${i}`} className="p-2.5 flex justify-between">
                        <div>
                          <p className="font-mono font-medium text-slate-900">{h.return_number}</p>
                          <p className="text-slate-500">
                            {h.reason} · {humanizeCode(h.resolution_type)}
                          </p>
                        </div>
                        <div className="text-right">
                          <StatusBadge value={h.status} />
                          <p className="text-[11px] text-slate-500 mt-1">
                            {formatDateTime(h.requested_at)}
                          </p>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </DetailDrawer>
    </AppShell>
  );
}
