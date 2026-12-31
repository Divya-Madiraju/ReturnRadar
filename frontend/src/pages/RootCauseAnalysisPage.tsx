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
import type { RootCauseResponse } from "../types/api";
import { formatCurrency, formatNumber, formatPct, humanizeCode } from "../utils/format";

export function RootCauseAnalysisPage() {
  const { filters } = useGlobalFilters();
  const filterKey = JSON.stringify(filters);
  const [selectedDim, setSelectedDim] = useState<
    RootCauseResponse["root_cause_dimensions"][number] | null
  >(null);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.rootCauses.get(filters),
    [filterKey]
  );

  type ProdRcRow = RootCauseResponse["product_root_causes"][number];
  const prodCols: ColumnDef<ProdRcRow>[] = [
    {
      key: "sku",
      header: "SKU / Product",
      sortValue: (r) => r.sku,
      render: (r) => (
        <div>
          <p className="font-mono font-medium text-slate-900">{r.sku}</p>
          <p className="text-[11px] text-slate-500">{r.product_name}</p>
        </div>
      ),
    },
    {
      key: "primary",
      header: "Primary Driver",
      render: (r) => <StatusBadge value="high" label={humanizeCode(r.primary_root_cause)} />,
    },
    {
      key: "secondary",
      header: "Secondary Driver",
      render: (r) =>
        r.secondary_root_cause ? humanizeCode(r.secondary_root_cause) : "—",
    },
    {
      key: "sizing",
      header: "Sizing Chart",
      render: (r) => (
        <StatusBadge
          value={r.has_sizing_chart ? "healthy" : "warning"}
          label={r.has_sizing_chart ? "Present" : "Missing"}
        />
      ),
    },
    {
      key: "desc",
      header: "Listing Accuracy",
      align: "right",
      sortValue: (r) => r.description_accuracy_score,
      render: (r) => formatPct(r.description_accuracy_score * 100, 0),
    },
    {
      key: "units",
      header: "Returned",
      align: "right",
      sortValue: (r) => r.returned_units,
      render: (r) => formatNumber(r.returned_units),
    },
    {
      key: "impact",
      header: "Net Cost",
      align: "right",
      sortValue: (r) => r.net_impact,
      render: (r) => formatCurrency(r.net_impact),
    },
  ];

  return (
    <AppShell
      title="Root Cause Analysis"
      subtitle="Evidence-backed attribution across quality, sizing, descriptions, packaging, delivery, & feedback"
      showFilterBar
    >
      {loading && <PageLoadingState label="Correlating cross-domain root causes..." />}
      {error && <PageErrorState message={error} onRetry={reload} />}

      {data && !loading && !error && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <KpiCard
              label="Units Analyzed"
              value={formatNumber(data.summary.total_returned_units_analyzed)}
              tone="blue"
            />
            <KpiCard
              label="Preventable Returns"
              value={formatNumber(data.summary.preventable_returned_units)}
              hint={`${formatPct(data.summary.preventable_share_pct)} preventable share`}
              tone="amber"
            />
            <KpiCard
              label="Dimensions Evaluated"
              value={formatNumber(data.summary.dimensions_evaluated)}
            />
            <KpiCard
              label="Top Systemic Driver"
              value={data.summary.top_systemic_driver}
              tone="rose"
            />
          </div>

          <ChartCard
            title="Root Cause Impact Ranking"
            subtitle="Returned units attributed to each systemic operational dimension"
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={data.root_cause_dimensions}
                  layout="vertical"
                  margin={{ left: 40 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="label" width={190} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar
                    dataKey="affected_returns"
                    name="Affected Units"
                    fill="#1d4ed8"
                    radius={[0, 3, 3, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
            {data.root_cause_dimensions.map((dim) => (
              <button
                key={dim.dimension}
                type="button"
                onClick={() => setSelectedDim(dim)}
                className="text-left bg-white border border-slate-200 hover:border-blue-400 rounded-lg p-3.5 shadow-sm transition-colors flex flex-col justify-between gap-2"
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <StatusBadge value={dim.severity} />
                    <span className="text-xs font-semibold text-slate-700 tabular-nums">
                      {formatPct(dim.share_of_returns_pct)}
                    </span>
                  </div>
                  <p className="text-xs font-semibold text-slate-900">{dim.label}</p>
                  <p className="text-[11px] text-slate-600 mt-1 line-clamp-3">
                    {dim.explanation}
                  </p>
                </div>
                <div className="pt-2 border-t border-slate-100 flex justify-between text-[11px] text-slate-500">
                  <span>{dim.affected_returns} units</span>
                  <span className="font-medium text-blue-700">Inspect evidence →</span>
                </div>
              </button>
            ))}
          </div>

          <div>
            <h2 className="text-sm font-semibold text-slate-900 mb-2">
              SKU Root Cause Attribution Matrix
            </h2>
            <DataTable
              rows={data.product_root_causes}
              columns={prodCols}
              keyExtractor={(r) => r.product_id}
              searchFilter={(r, q) =>
                r.sku.toLowerCase().includes(q) ||
                r.product_name.toLowerCase().includes(q) ||
                r.primary_root_cause.toLowerCase().includes(q)
              }
              searchPlaceholder="Search SKU, product, or root cause..."
            />
          </div>
        </div>
      )}

      <DetailDrawer
        open={Boolean(selectedDim)}
        onClose={() => setSelectedDim(null)}
        title={selectedDim?.label ?? "Root Cause Evidence"}
        subtitle={
          selectedDim
            ? `${selectedDim.affected_returns} affected returns (${selectedDim.share_of_returns_pct}%)`
            : undefined
        }
      >
        {selectedDim && (
          <div className="space-y-4 text-xs">
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-2">
              <div className="flex justify-between items-center">
                <StatusBadge value={selectedDim.severity} />
                <span className="font-semibold text-slate-900 tabular-nums">
                  Exposure: {formatCurrency(selectedDim.financial_impact)}
                </span>
              </div>
              <p className="text-slate-800">{selectedDim.explanation}</p>
            </div>

            <div className="border border-emerald-200 bg-emerald-50 rounded-lg p-3">
              <p className="font-semibold text-emerald-900 mb-1">Recommended Mitigation</p>
              <p className="text-emerald-900">{selectedDim.recommended_action}</p>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 mb-1.5">Supporting Telemetry Evidence</h3>
              <pre className="bg-slate-900 text-slate-100 rounded-lg p-3 text-[11px] overflow-x-auto">
                {JSON.stringify(selectedDim.evidence, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </DetailDrawer>
    </AppShell>
  );
}
