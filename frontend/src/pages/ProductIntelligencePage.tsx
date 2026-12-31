import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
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
import type { ProductDrilldownResponse, ProductLeaderboardRow } from "../types/api";
import { formatCurrency, formatDateTime, formatNumber, formatPct, humanizeCode } from "../utils/format";

type LeaderboardTab =
  | "products"
  | "highest"
  | "lowest"
  | "rising"
  | "defects"
  | "investigation";

export function ProductIntelligencePage() {
  const { filters } = useGlobalFilters();
  const filterKey = JSON.stringify(filters);
  const [tab, setTab] = useState<LeaderboardTab>("products");
  const [selectedSku, setSelectedSku] = useState<ProductLeaderboardRow | null>(null);
  const [drilldown, setDrilldown] = useState<ProductDrilldownResponse | null>(null);
  const [drillLoading, setDrillLoading] = useState(false);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.analytics.products(filters),
    [filterKey]
  );

  const openSkuDrilldown = async (row: ProductLeaderboardRow) => {
    setSelectedSku(row);
    setDrilldown(null);
    setDrillLoading(true);
    try {
      const res = await apiClient.analytics.productDetail(row.product_id);
      setDrilldown(res);
    } finally {
      setDrillLoading(false);
    }
  };

  const tabRows: ProductLeaderboardRow[] = data
    ? tab === "highest"
      ? data.highest_return_products
      : tab === "lowest"
        ? data.lowest_return_products
        : tab === "rising"
          ? data.rising_return_products
          : tab === "defects"
            ? data.recurring_defect_products
            : tab === "investigation"
              ? data.investigation_candidates
              : data.products
    : [];

  const totalLoss = data
    ? data.products.reduce((acc, p) => acc + p.net_return_loss, 0)
    : 0;
  const avgRate =
    data && data.products.length > 0
      ? data.products.reduce((acc, p) => acc + p.return_rate_pct, 0) / data.products.length
      : 0;

  const columns: ColumnDef<ProductLeaderboardRow>[] = [
    {
      key: "sku",
      header: "SKU",
      sortValue: (r) => r.sku,
      render: (r) => <span className="font-mono font-medium text-slate-900">{r.sku}</span>,
    },
    {
      key: "name",
      header: "Product",
      sortValue: (r) => r.name,
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.name}</p>
          <p className="text-[11px] text-slate-500">
            {r.category} · {r.brand}
          </p>
        </div>
      ),
    },
    {
      key: "rate",
      header: "Return Rate",
      align: "right",
      sortValue: (r) => r.return_rate_pct,
      render: (r) => (
        <span className="font-semibold text-slate-900">{formatPct(r.return_rate_pct)}</span>
      ),
    },
    {
      key: "returned",
      header: "Returned / Sold",
      align: "right",
      sortValue: (r) => r.returned_units,
      render: (r) => `${r.returned_units} / ${r.sold_units}`,
    },
    {
      key: "delta",
      header: "30d Trend",
      align: "right",
      sortValue: (r) => r.return_trend_delta_pct,
      render: (r) => (
        <StatusBadge
          value={
            r.return_trend_delta_pct >= 10
              ? "critical"
              : r.return_trend_delta_pct > 0
                ? "warning"
                : "healthy"
          }
          label={`${r.return_trend_delta_pct > 0 ? "+" : ""}${r.return_trend_delta_pct}%`}
        />
      ),
    },
    {
      key: "defects",
      header: "QC Defects",
      align: "right",
      sortValue: (r) => r.defect_count,
      render: (r) => formatNumber(r.defect_count),
    },
    {
      key: "net_loss",
      header: "Net Loss",
      align: "right",
      sortValue: (r) => r.net_return_loss,
      render: (r) => formatCurrency(r.net_return_loss),
    },
    {
      key: "status",
      header: "Triage",
      render: (r) => (
        <StatusBadge
          value={r.needs_investigation ? "high" : "healthy"}
          label={r.needs_investigation ? "Investigate" : "Normal"}
        />
      ),
    },
  ];

  return (
    <AppShell
      title="Product Intelligence"
      subtitle="SKU return leaderboards, profitability erosion, defect clusters, and drilldowns"
      showFilterBar
    >
      {loading && <PageLoadingState label="Loading SKU return intelligence..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <KpiCard
              label="Tracked SKUs"
              value={formatNumber(data.products.length)}
              tone="blue"
            />
            <KpiCard
              label="Mean SKU Return Rate"
              value={formatPct(avgRate)}
            />
            <KpiCard
              label="Investigation Candidates"
              value={formatNumber(data.investigation_candidates.length)}
              tone="rose"
            />
            <KpiCard
              label="Recurring Defect SKUs"
              value={formatNumber(data.recurring_defect_products.length)}
              tone="amber"
            />
            <KpiCard
              label="Cumulative Net Loss"
              value={formatCurrency(totalLoss)}
              tone="rose"
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <ChartCard
              title="Category Return Rate Comparison"
              subtitle="Return rate (%) across product categories"
            >
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.category_comparisons}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="return_rate_pct" name="Return Rate (%)" fill="#1d4ed8" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Brand Return Performance"
              subtitle="Return volume & rate by manufacturer brand"
            >
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.brand_comparisons}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="brand" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="return_rate_pct" name="Return Rate (%)" fill="#0d9488" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="space-y-3">
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ["products", "All SKUs"],
                  ["highest", "Highest Return"],
                  ["lowest", "Lowest Return"],
                  ["rising", "Rising Rate"],
                  ["defects", "Recurring Defects"],
                  ["investigation", "Needs Investigation"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    tab === key
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <DataTable
              rows={tabRows}
              columns={columns}
              keyExtractor={(r) => r.product_id}
              onRowClick={(r) => void openSkuDrilldown(r)}
              searchFilter={(r, q) =>
                r.sku.toLowerCase().includes(q) ||
                r.name.toLowerCase().includes(q) ||
                r.brand.toLowerCase().includes(q)
              }
              searchPlaceholder="Search SKU, product name, or brand..."
            />
          </div>
        </div>
      )}

      <DetailDrawer
        open={Boolean(selectedSku)}
        onClose={() => setSelectedSku(null)}
        title={selectedSku ? `${selectedSku.sku} — ${selectedSku.name}` : "SKU Drilldown"}
        subtitle={
          selectedSku
            ? `${selectedSku.category} · Supplier: ${selectedSku.supplier}`
            : undefined
        }
      >
        {selectedSku && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 border border-slate-200 rounded-lg p-3">
              <div>
                <p className="text-slate-500">Top Return Reason</p>
                <p className="font-semibold text-slate-900 mt-0.5">{selectedSku.top_reason}</p>
              </div>
              <div>
                <p className="text-slate-500">Batch Code</p>
                <p className="font-mono font-medium text-slate-900 mt-0.5">
                  {selectedSku.batch_code ?? "N/A"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Gross Revenue</p>
                <p className="font-semibold text-slate-900 mt-0.5 tabular-nums">
                  {formatCurrency(selectedSku.gross_revenue)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Net Profit After Returns</p>
                <p className="font-semibold text-emerald-700 mt-0.5 tabular-nums">
                  {formatCurrency(selectedSku.net_profit)}
                </p>
              </div>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Recent SKU Return History</h3>
              {drillLoading && <PageLoadingState label="Fetching SKU history..." />}
              {!drillLoading && drilldown && (
                <div className="border border-slate-200 rounded divide-y divide-slate-100">
                  {drilldown.return_history.length === 0 ? (
                    <p className="p-3 text-slate-500">No historical return claims logged.</p>
                  ) : (
                    drilldown.return_history.map((h, i) => (
                      <div key={`${h.return_number}-${i}`} className="p-2.5 flex justify-between">
                        <div>
                          <p className="font-mono font-medium text-slate-900">{h.return_number}</p>
                          <p className="text-slate-500">
                            {h.reason} · {humanizeCode(h.condition_reported)} (Qty {h.quantity})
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
