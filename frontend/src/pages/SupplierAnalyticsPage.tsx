import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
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
import { DetailDrawer } from "../components/ui/DetailDrawer";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import type { SupplierScorecardRow } from "../types/api";
import { formatCurrency, formatNumber, formatPct } from "../utils/format";

export function SupplierAnalyticsPage() {
  const { filters } = useGlobalFilters();
  const filterKey = JSON.stringify(filters);
  const [selected, setSelected] = useState<SupplierScorecardRow | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.analytics.suppliers(filters),
    [filterKey]
  );

  const suppliers = data?.suppliers ?? [];
  const totalDefects = suppliers.reduce((s, r) => s + r.defect_count, 0);
  const avgScore = suppliers.length
    ? suppliers.reduce((s, r) => s + r.performance_score, 0) / suppliers.length
    : 0;

  const supCols: ColumnDef<SupplierScorecardRow>[] = [
    {
      key: "name",
      header: "Supplier",
      sortValue: (r) => r.name,
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.name}</p>
          <p className="text-[11px] text-slate-500">
            {r.code} · {r.region} · {r.lead_time_days}d lead
          </p>
        </div>
      ),
    },
    {
      key: "return_rate",
      header: "Return Rate",
      align: "right",
      sortValue: (r) => r.return_rate_pct,
      render: (r) => formatPct(r.return_rate_pct),
    },
    {
      key: "defects",
      header: "Defects",
      align: "right",
      sortValue: (r) => r.defect_count,
      render: (r) => formatNumber(r.defect_count),
    },
    {
      key: "score",
      header: "Score",
      align: "right",
      sortValue: (r) => r.performance_score,
      render: (r) => (
        <span className="font-semibold text-slate-900">{r.performance_score.toFixed(1)}</span>
      ),
    },
    {
      key: "top_reason",
      header: "Primary Reason",
      render: (r) => r.top_return_reason,
    },
    {
      key: "returned_val",
      header: "Returned Value",
      align: "right",
      sortValue: (r) => r.returned_value,
      render: (r) => formatCurrency(r.returned_value),
    },
    {
      key: "tier",
      header: "Quality Tier",
      render: (r) => <StatusBadge value={r.status_tier} />,
    },
  ];

  const supplierBatches = selected
    ? (data?.batch_analysis ?? []).filter((b) => b.supplier_id === selected.supplier_id)
    : [];

  return (
    <AppShell
      title="Supplier Analytics"
      subtitle="Vendor quality scoring, defect density, batch traceability, and improvement plans"
      showFilterBar
    >
      {loading && <PageLoadingState label="Computing supplier scorecards..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <KpiCard label="Active Suppliers" value={formatNumber(suppliers.length)} tone="blue" />
            <KpiCard
              label="Flagged Vendors"
              value={formatNumber(data.flagged_suppliers.length)}
              tone="rose"
            />
            <KpiCard label="Logged QC Defects" value={formatNumber(totalDefects)} tone="amber" />
            <KpiCard
              label="Avg Performance Score"
              value={`${avgScore.toFixed(1)} / 100`}
              tone="emerald"
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="Vendor Quality Score vs Return Rate"
              subtitle="Performance index (0-100) compared against vendor return rate (%)"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={suppliers}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar
                      dataKey="performance_score"
                      name="Performance Score"
                      fill="#1d4ed8"
                      radius={[3, 3, 0, 0]}
                    />
                    <Bar
                      dataKey="return_rate_pct"
                      name="Return Rate (%)"
                      fill="#d97706"
                      radius={[3, 3, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Product Batch Quality Hotspots"
              subtitle="Top manufacturing batches by returned units and confirmed defects"
            >
              <div className="overflow-x-auto max-h-64 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                      <th className="py-2 pr-3">Batch</th>
                      <th className="py-2 pr-3">Supplier</th>
                      <th className="py-2 pr-3 text-right">Returned</th>
                      <th className="py-2 pr-3 text-right">Defects</th>
                      <th className="py-2">SKUs</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.batch_analysis.slice(0, 8).map((b) => (
                      <tr key={`${b.supplier_id}-${b.batch_code}`}>
                        <td className="py-2 pr-3 font-mono font-medium text-slate-900">
                          {b.batch_code}
                        </td>
                        <td className="py-2 pr-3 text-slate-700">{b.supplier_name}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{b.returned_units}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{b.defect_count}</td>
                        <td className="py-2 font-mono text-[11px] text-slate-500">
                          {b.affected_skus.join(", ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>
          </div>

          <DataTable
            rows={suppliers}
            columns={supCols}
            keyExtractor={(r) => r.supplier_id}
            onRowClick={(r) => setSelected(r)}
            searchFilter={(r, q) =>
              r.name.toLowerCase().includes(q) ||
              r.region.toLowerCase().includes(q) ||
              r.code.toLowerCase().includes(q)
            }
            searchPlaceholder="Search supplier name, code, or region..."
          />
        </div>
      )}

      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.name ?? "Supplier Details"}
        subtitle={selected ? `${selected.code} · ${selected.region}` : undefined}
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">Quality Tier</span>
                <StatusBadge value={selected.status_tier} />
              </div>
              <p className="text-slate-700 pt-1">{selected.recommendation}</p>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Monthly Return Trend</h3>
              <div className="h-44 border border-slate-200 rounded-lg p-2">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={selected.monthly_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="returns" stroke="#1d4ed8" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Reasons Breakdown</h3>
              <div className="border border-slate-200 rounded divide-y divide-slate-100">
                {selected.reasons_breakdown.map((rb) => (
                  <div key={rb.reason} className="px-3 py-2 flex justify-between">
                    <span className="text-slate-800">{rb.reason}</span>
                    <span className="font-semibold tabular-nums">{rb.count}</span>
                  </div>
                ))}
              </div>
            </div>

            {supplierBatches.length > 0 && (
              <div>
                <h3 className="font-semibold text-slate-900 mb-2">Associated Batches</h3>
                <div className="border border-slate-200 rounded divide-y divide-slate-100">
                  {supplierBatches.map((b) => (
                    <div key={b.batch_code} className="px-3 py-2 flex justify-between">
                      <span className="font-mono font-medium">{b.batch_code}</span>
                      <span>
                        {b.returned_units} returns · {b.defect_count} defects
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </DetailDrawer>
    </AppShell>
  );
}
