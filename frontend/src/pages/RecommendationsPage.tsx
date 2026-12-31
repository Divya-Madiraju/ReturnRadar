import { useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { DataTable } from "../components/ui/DataTable";
import type { ColumnDef } from "../components/ui/DataTable";
import { DetailDrawer } from "../components/ui/DetailDrawer";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useAsyncData } from "../hooks/useAsyncData";
import type { RecommendationItem } from "../types/api";
import { formatDateTime, formatNumber, humanizeCode } from "../utils/format";

export function RecommendationsPage() {
  const { hasPermission } = useAuth();
  const canGenerate = hasPermission("ml:run");
  const canTriage = hasPermission("risk:investigate");

  const [catFilter, setCatFilter] = useState("");
  const [prioFilter, setPrioFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [generating, setGenerating] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);
  const [selected, setSelected] = useState<RecommendationItem | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    () =>
      apiClient.recommendations.list({
        category: catFilter || undefined,
        priority: prioFilter || undefined,
        status: statusFilter || undefined,
      }),
    [catFilter, prioFilter, statusFilter]
  );

  const handleRegenerate = async () => {
    setGenerating(true);
    setBanner(null);
    try {
      const res = await apiClient.recommendations.generate();
      setBanner(
        `Evaluated telemetry and updated ${String(res.recommendations_generated_or_updated ?? 0)} recommendations.`
      );
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Failed to regenerate recommendations");
    } finally {
      setGenerating(false);
    }
  };

  const handleStatusUpdate = async (id: string, nextStatus: string) => {
    try {
      await apiClient.recommendations.updateStatus(id, nextStatus);
      setBanner(`Recommendation moved to ${humanizeCode(nextStatus)}.`);
      setSelected(null);
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Failed to update status");
    }
  };

  const cols: ColumnDef<RecommendationItem>[] = [
    {
      key: "priority",
      header: "Priority",
      sortValue: (r) => r.priority,
      render: (r) => <StatusBadge value={r.priority} />,
    },
    {
      key: "problem",
      header: "Identified Problem & Impact",
      render: (r) => (
        <div className="max-w-lg">
          <p className="font-medium text-slate-900">{r.problem_title}</p>
          <p className="text-[11px] text-slate-500 mt-0.5 line-clamp-2">{r.potential_impact}</p>
        </div>
      ),
    },
    {
      key: "category",
      header: "Category",
      sortValue: (r) => r.category,
      render: (r) => humanizeCode(r.category),
    },
    {
      key: "status",
      header: "Status",
      sortValue: (r) => r.status,
      render: (r) => <StatusBadge value={r.status} />,
    },
    {
      key: "updated",
      header: "Updated",
      sortValue: (r) => r.updated_at,
      render: (r) => formatDateTime(r.updated_at),
    },
  ];

  return (
    <AppShell
      title="Recommendations"
      subtitle="Evidence-grounded mitigation actions without unsupported guarantees"
      actions={
        <div className="flex gap-2">
          {canGenerate && (
            <button
              type="button"
              disabled={generating}
              onClick={() => void handleRegenerate()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {generating ? "Generating..." : "Refresh Recommendations"}
            </button>
          )}
          <button
            type="button"
            onClick={reload}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      }
    >
      <div className="space-y-5">
        {banner && (
          <div className="text-xs font-medium text-blue-900 bg-blue-50 border border-blue-200 rounded-lg px-4 py-2.5">
            {banner}
          </div>
        )}

        {loading && <PageLoadingState label="Loading intelligence recommendations..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <KpiCard
                label="Total Recommendations"
                value={formatNumber(data.all_count)}
                tone="blue"
              />
              <KpiCard
                label="Critical Priority"
                value={formatNumber(data.priority_breakdown.critical ?? 0)}
                tone="rose"
              />
              <KpiCard
                label="In Progress / Open"
                value={formatNumber(
                  (data.status_breakdown.open ?? 0) + (data.status_breakdown.in_progress ?? 0)
                )}
                tone="amber"
              />
              <KpiCard
                label="Implemented Actions"
                value={formatNumber(data.status_breakdown.implemented ?? 0)}
                tone="emerald"
              />
            </div>

            <div className="bg-white border border-slate-200 rounded-lg p-3 flex flex-wrap gap-3 text-xs shadow-sm">
              <select
                aria-label="Filter Category"
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                <option value="">All Categories</option>
                {Object.keys(data.category_breakdown).map((c) => (
                  <option key={c} value={c}>
                    {humanizeCode(c)} ({data.category_breakdown[c]})
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter Priority"
                value={prioFilter}
                onChange={(e) => setPrioFilter(e.target.value)}
                className="h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                <option value="">All Priorities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>

              <select
                aria-label="Filter Status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                <option value="">All Statuses</option>
                <option value="open">Open</option>
                <option value="in_progress">In Progress</option>
                <option value="implemented">Implemented</option>
                <option value="dismissed">Dismissed</option>
              </select>
            </div>

            <DataTable
              rows={data.items}
              columns={cols}
              keyExtractor={(r) => r.id}
              onRowClick={(r) => setSelected(r)}
              searchFilter={(r, q) =>
                r.problem_title.toLowerCase().includes(q) ||
                r.recommended_action.toLowerCase().includes(q)
              }
              searchPlaceholder="Search recommendations..."
            />
          </>
        )}
      </div>

      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.problem_title ?? "Recommendation"}
        subtitle={selected ? `${humanizeCode(selected.category)} · ${selected.target_entity_type}` : undefined}
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center gap-2">
              <StatusBadge value={selected.priority} />
              <StatusBadge value={selected.status} />
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-2">
              <p className="font-semibold text-slate-900">Recommended Action</p>
              <p className="text-slate-700">{selected.recommended_action}</p>
            </div>

            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 space-y-1">
              <p className="font-semibold text-blue-900">Observed Business Exposure</p>
              <p className="text-blue-900">{selected.potential_impact}</p>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 mb-1.5">Supporting Evidence</h3>
              <pre className="bg-slate-900 text-slate-100 rounded-lg p-3 text-[11px] overflow-x-auto">
                {JSON.stringify(selected.evidence, null, 2)}
              </pre>
            </div>

            {canTriage && (
              <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-200">
                {(["open", "in_progress", "implemented", "dismissed"] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => void handleStatusUpdate(selected.id, st)}
                    className="px-3 py-1.5 rounded bg-slate-900 hover:bg-blue-700 text-white font-medium"
                  >
                    Mark {humanizeCode(st)}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </DetailDrawer>
    </AppShell>
  );
}
