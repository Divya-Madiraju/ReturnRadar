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
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import { formatCurrency, formatNumber, formatPct, humanizeCode } from "../utils/format";

export function FinancialAnalyticsPage() {
  const { filters } = useGlobalFilters();
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("monthly");
  const filterKey = JSON.stringify(filters);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.analytics.financials(period, filters),
    [period, filterKey]
  );

  type ProdFinRow = NonNullable<typeof data>["product_breakdown"][number];
  const prodCols: ColumnDef<ProdFinRow>[] = [
    {
      key: "sku",
      header: "SKU",
      sortValue: (r) => r.sku,
      render: (r) => <span className="font-mono font-medium text-slate-900">{r.sku}</span>,
    },
    {
      key: "product",
      header: "Product",
      sortValue: (r) => r.product_name,
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.product_name}</p>
          <p className="text-[11px] text-slate-500">{r.category}</p>
        </div>
      ),
    },
    {
      key: "units",
      header: "Units",
      align: "right",
      sortValue: (r) => r.returned_units,
      render: (r) => formatNumber(r.returned_units),
    },
    {
      key: "ret_val",
      header: "Returned Value",
      align: "right",
      sortValue: (r) => r.returned_value,
      render: (r) => formatCurrency(r.returned_value),
    },
    {
      key: "rec_val",
      header: "Inventory Recovery",
      align: "right",
      sortValue: (r) => r.recoverable_value,
      render: (r) => (
        <span className="text-emerald-700 font-medium">
          {formatCurrency(r.recoverable_value)}
        </span>
      ),
    },
    {
      key: "proc_cost",
      header: "Processing Cost",
      align: "right",
      sortValue: (r) => r.processing_cost,
      render: (r) => formatCurrency(r.processing_cost),
    },
    {
      key: "net",
      header: "Net Economic Impact",
      align: "right",
      sortValue: (r) => r.net_impact,
      render: (r) => <span className="font-semibold text-rose-700">{formatCurrency(r.net_impact)}</span>,
    },
  ];

  const dispositionData = data
    ? Object.entries(data.recovery_by_disposition).map(([disp, val]) => ({
        disposition: humanizeCode(disp),
        recovery_value: val,
      }))
    : [];

  return (
    <AppShell
      title="Financial Analytics"
      subtitle="Distinguishes refund payouts from recoverable stock, logistics expenses, and true net impact"
      showFilterBar
      actions={
        <div className="inline-flex rounded-md border border-slate-200 bg-white overflow-hidden">
          {(["daily", "weekly", "monthly"] as const).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setPeriod(p)}
              className={`px-2.5 py-1 text-xs font-medium capitalize ${
                period === p ? "bg-blue-700 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      }
    >
      {loading && <PageLoadingState label="Computing financial recovery & net impact..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <KpiCard
              label="Returned Product Value"
              value={formatCurrency(data.summary.total_returned_product_value)}
              hint={`Gross Rev: ${formatCurrency(data.summary.gross_revenue)}`}
              tone="blue"
            />
            <KpiCard
              label="Refund Expenditure"
              value={formatCurrency(data.summary.refund_expenditure)}
              hint={`Pending: ${formatCurrency(data.summary.pending_refund_exposure)}`}
              tone="amber"
            />
            <KpiCard
              label="Recoverable Inventory"
              value={formatCurrency(data.summary.recoverable_inventory_value)}
              hint={`${formatPct(data.summary.inventory_recovery_rate_pct)} recovery rate`}
              tone="emerald"
            />
            <KpiCard
              label="Logistics & Shipping"
              value={formatCurrency(
                data.summary.return_shipping_expenses + data.summary.reverse_logistics_costs
              )}
              hint={`Handling: ${formatCurrency(data.summary.return_processing_costs)}`}
            />
            <KpiCard
              label="Replacement Cost"
              value={formatCurrency(data.summary.replacement_costs)}
              hint={`Restock fees: ${formatCurrency(data.summary.restocking_fees_recovered)}`}
            />
            <KpiCard
              label="Net Economic Impact"
              value={formatCurrency(data.summary.net_economic_impact)}
              hint={`${formatPct(data.summary.margin_erosion_pct)} gross margin erosion`}
              tone="rose"
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title={`Return Financial Flow (${humanizeCode(period)})`}
              subtitle="Returned merchandise value, QC recovery, and net economic loss over time"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={data.timeseries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => formatCurrency(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar
                      dataKey="returned_value"
                      name="Returned Value"
                      fill="#1d4ed8"
                      radius={[3, 3, 0, 0]}
                    />
                    <Bar
                      dataKey="recoverable_value"
                      name="Recovered Stock"
                      fill="#0d9488"
                      radius={[3, 3, 0, 0]}
                    />
                    <Line
                      type="monotone"
                      dataKey="net_economic_impact"
                      name="Net Impact"
                      stroke="#be123c"
                      strokeWidth={2}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Category Financial Impact"
              subtitle="Returned value vs QC recoverable inventory across categories"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.category_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => formatCurrency(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="returned_value" name="Returned Value" fill="#64748b" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="recoverable_value" name="Recovery Value" fill="#0d9488" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="net_impact" name="Net Impact" fill="#be123c" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          {dispositionData.length > 0 && (
            <ChartCard
              title="Inventory Recovery by QC Disposition"
              subtitle="Value recaptured via restocking, repair/refurbishment, or salvage"
            >
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {dispositionData.map((d) => (
                  <div
                    key={d.disposition}
                    className="border border-slate-200 rounded-lg px-3 py-2.5 bg-slate-50"
                  >
                    <p className="text-[11px] font-medium text-slate-500">{d.disposition}</p>
                    <p className="text-base font-bold text-slate-900 tabular-nums mt-0.5">
                      {formatCurrency(d.recovery_value)}
                    </p>
                  </div>
                ))}
              </div>
            </ChartCard>
          )}

          <div>
            <h2 className="text-sm font-semibold text-slate-900 mb-2">
              Product-Level Net Financial Exposure
            </h2>
            <DataTable
              rows={data.product_breakdown}
              columns={prodCols}
              keyExtractor={(r) => r.sku}
              searchFilter={(r, q) =>
                r.sku.toLowerCase().includes(q) ||
                r.product_name.toLowerCase().includes(q) ||
                r.category.toLowerCase().includes(q)
              }
              searchPlaceholder="Search SKU, product, or category..."
            />
          </div>
        </div>
      )}
    </AppShell>
  );
}
