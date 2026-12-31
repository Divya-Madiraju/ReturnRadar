import { useState } from "react";
import type { FormEvent } from "react";
import { ClipboardPlus, RefreshCw } from "lucide-react";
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
import type { DefectItem, InspectionItem, ReturnRequest } from "../types/api";
import { formatCurrency, formatDateTime, formatNumber, humanizeCode } from "../utils/format";

export function ReturnInspectionPage() {
  const { hasPermission } = useAuth();
  const canInspect = hasPermission("inspections:write");

  const [tab, setTab] = useState<"inspections" | "defects">("inspections");
  const [decisionFilter, setDecisionFilter] = useState("");
  const [selected, setSelected] = useState<InspectionItem | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Create Inspection state
  const [createOpen, setCreateOpen] = useState(false);
  const [returnsList, setReturnsList] = useState<ReturnRequest[]>([]);
  const [selectedReturnId, setSelectedReturnId] = useState("");
  const [conditionGrade, setConditionGrade] = useState("like_new");
  const [qcDecision, setQcDecision] = useState("restock");
  const [notes, setNotes] = useState("");
  const [defectCode, setDefectCode] = useState("");
  const [defectSeverity, setDefectSeverity] = useState("medium");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    async () => {
      const [inspRes, defectRes] = await Promise.all([
        apiClient.inspections.list(decisionFilter || undefined),
        apiClient.inspections.defects(),
      ]);
      return { inspRes, defectRes };
    },
    [decisionFilter]
  );

  const openLogInspection = async () => {
    setCreateOpen(true);
    setFormError(null);
    try {
      const rmas = await apiClient.returns.list({ limit: 40 });
      const withItems = rmas.items.filter((r) => r.items.length > 0);
      setReturnsList(withItems);
      if (withItems[0]) setSelectedReturnId(withItems[0].id);
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : "Failed to load return requests");
    }
  };

  const handleSubmitInspection = async (e: FormEvent) => {
    e.preventDefault();
    const rma = returnsList.find((r) => r.id === selectedReturnId);
    if (!rma || !rma.items[0]) return;
    setSubmitting(true);
    setFormError(null);
    try {
      await apiClient.inspections.create({
        return_request_id: rma.id,
        return_item_id: rma.items[0].id,
        condition_grade: conditionGrade,
        qc_decision: qcDecision,
        notes: notes || undefined,
        defect_code: defectCode.trim() || undefined,
        defect_severity: defectSeverity,
      });
      setCreateOpen(false);
      setNotes("");
      setDefectCode("");
      setBanner(`Logged QC ${qcDecision} inspection for ${rma.return_number}.`);
      reload();
    } catch (err: unknown) {
      setFormError(err instanceof ApiError ? err.message : "Unable to record inspection");
    } finally {
      setSubmitting(false);
    }
  };

  const inspCols: ColumnDef<InspectionItem>[] = [
    {
      key: "grade",
      header: "Condition Grade",
      sortValue: (r) => r.condition_grade,
      render: (r) => <StatusBadge value={r.condition_grade} />,
    },
    {
      key: "decision",
      header: "QC Disposition",
      sortValue: (r) => r.qc_decision,
      render: (r) => <StatusBadge value={r.qc_decision} />,
    },
    {
      key: "flags",
      header: "Eligibility",
      render: (r) =>
        r.restock_eligible
          ? "Restockable"
          : r.repair_eligible
            ? "Repair / Refurb"
            : "Dispose / Hold",
    },
    {
      key: "recovery",
      header: "Recovery Est.",
      align: "right",
      sortValue: (r) => Number(r.recovery_estimate),
      render: (r) => formatCurrency(r.recovery_estimate),
    },
    {
      key: "date",
      header: "Inspected At",
      sortValue: (r) => r.inspected_at,
      render: (r) => formatDateTime(r.inspected_at),
    },
  ];

  const defectCols: ColumnDef<DefectItem>[] = [
    {
      key: "code",
      header: "Defect Code",
      render: (r) => <span className="font-mono font-semibold text-slate-900">{r.defect_code}</span>,
    },
    {
      key: "severity",
      header: "Severity",
      render: (r) => <StatusBadge value={r.severity} />,
    },
    {
      key: "batch",
      header: "Batch Code",
      render: (r) => <span className="font-mono">{r.batch_code ?? "N/A"}</span>,
    },
    {
      key: "desc",
      header: "Description",
      render: (r) => r.description ?? "—",
    },
    {
      key: "created",
      header: "Logged",
      render: (r) => formatDateTime(r.created_at),
    },
  ];

  return (
    <AppShell
      title="Return Inspection"
      subtitle="Quality control grading, defect logging, restock vs repair disposition, & recovery values"
      actions={
        <div className="flex gap-2">
          {canInspect && (
            <button
              type="button"
              onClick={() => void openLogInspection()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800"
            >
              <ClipboardPlus className="w-3.5 h-3.5" />
              Log Inspection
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
          <div className="text-xs font-medium text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-4 py-2.5">
            {banner}
          </div>
        )}

        {loading && <PageLoadingState label="Loading QC inspections & defect logs..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
              <KpiCard
                label="Total Inspections"
                value={formatNumber(data.inspRes.summary.total_inspections)}
                tone="blue"
              />
              <KpiCard
                label="Restock Approved"
                value={formatNumber(data.inspRes.summary.restock_count)}
                tone="emerald"
              />
              <KpiCard
                label="Repair / Refurb"
                value={formatNumber(data.inspRes.summary.repair_count)}
                tone="amber"
              />
              <KpiCard
                label="Dispose / Quarantine"
                value={formatNumber(
                  data.inspRes.summary.dispose_count + data.inspRes.summary.quarantine_count
                )}
                tone="rose"
              />
              <KpiCard
                label="Estimated Recovery"
                value={formatCurrency(data.inspRes.summary.total_recovery_estimate)}
                tone="emerald"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setTab("inspections")}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    tab === "inspections"
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  Inspections ({data.inspRes.items.length})
                </button>
                <button
                  type="button"
                  onClick={() => setTab("defects")}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    tab === "defects"
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  Defect Records ({data.defectRes.length})
                </button>
              </div>

              {tab === "inspections" && (
                <select
                  aria-label="Filter QC Decision"
                  value={decisionFilter}
                  onChange={(e) => setDecisionFilter(e.target.value)}
                  className="h-8 px-2.5 text-xs border border-slate-200 rounded bg-white"
                >
                  <option value="">All Dispositions</option>
                  <option value="restock">Restock</option>
                  <option value="repair">Repair</option>
                  <option value="dispose">Dispose</option>
                  <option value="quarantine">Quarantine</option>
                </select>
              )}
            </div>

            {tab === "inspections" ? (
              <DataTable
                rows={data.inspRes.items}
                columns={inspCols}
                keyExtractor={(r) => r.id}
                onRowClick={(r) => setSelected(r)}
              />
            ) : (
              <DataTable
                rows={data.defectRes}
                columns={defectCols}
                keyExtractor={(r) => r.id}
              />
            )}
          </>
        )}
      </div>

      {/* Inspection Detail Drawer */}
      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="QC Inspection Record"
        subtitle={selected ? `Decision: ${humanizeCode(selected.qc_decision)}` : undefined}
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 border border-slate-200 rounded-lg p-3">
              <div>
                <p className="text-slate-500">Condition Grade</p>
                <div className="mt-1">
                  <StatusBadge value={selected.condition_grade} />
                </div>
              </div>
              <div>
                <p className="text-slate-500">QC Disposition</p>
                <div className="mt-1">
                  <StatusBadge value={selected.qc_decision} />
                </div>
              </div>
              <div>
                <p className="text-slate-500">Recovery Estimate</p>
                <p className="font-semibold text-emerald-700 mt-1 tabular-nums">
                  {formatCurrency(selected.recovery_estimate)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Photos Attached</p>
                <p className="font-medium mt-1">{selected.photo_paths?.length ?? 0} file(s)</p>
              </div>
            </div>
            <div>
              <p className="font-semibold text-slate-900 mb-1">Inspection Notes</p>
              <p className="text-slate-700 bg-white border border-slate-200 rounded p-3">
                {selected.notes ?? "No notes recorded."}
              </p>
            </div>
          </div>
        )}
      </DetailDrawer>

      {/* Log Inspection Form Drawer */}
      <DetailDrawer
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Record Return Inspection"
        subtitle="Classifies returned product condition and updates inventory recovery estimate"
      >
        <form onSubmit={handleSubmitInspection} className="space-y-3.5 text-xs">
          <div>
            <label htmlFor="qc-rma" className="block font-medium text-slate-700 mb-1">
              Return Request (RMA)
            </label>
            <select
              id="qc-rma"
              value={selectedReturnId}
              onChange={(e) => setSelectedReturnId(e.target.value)}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              required
            >
              {returnsList.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.return_number} ({r.status})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="qc-grade" className="block font-medium text-slate-700 mb-1">
                Condition Grade
              </label>
              <select
                id="qc-grade"
                value={conditionGrade}
                onChange={(e) => setConditionGrade(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              >
                <option value="like_new">Like New</option>
                <option value="minor_wear">Minor Wear</option>
                <option value="repairable">Repairable</option>
                <option value="damaged">Damaged</option>
              </select>
            </div>
            <div>
              <label htmlFor="qc-dec" className="block font-medium text-slate-700 mb-1">
                QC Disposition
              </label>
              <select
                id="qc-dec"
                value={qcDecision}
                onChange={(e) => setQcDecision(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              >
                <option value="restock">Restock</option>
                <option value="repair">Repair</option>
                <option value="dispose">Dispose</option>
                <option value="quarantine">Quarantine</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="qc-def" className="block font-medium text-slate-700 mb-1">
                Defect Code (Optional)
              </label>
              <input
                id="qc-def"
                type="text"
                value={defectCode}
                onChange={(e) => setDefectCode(e.target.value)}
                placeholder="e.g. AUDIO_CRACKLE"
                className="w-full h-9 px-2.5 border border-slate-300 rounded"
              />
            </div>
            <div>
              <label htmlFor="qc-sev" className="block font-medium text-slate-700 mb-1">
                Defect Severity
              </label>
              <select
                id="qc-sev"
                value={defectSeverity}
                onChange={(e) => setDefectSeverity(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="qc-notes" className="block font-medium text-slate-700 mb-1">
              Inspection Notes
            </label>
            <textarea
              id="qc-notes"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full p-2.5 border border-slate-300 rounded"
            />
          </div>

          {formError && <p className="text-rose-700">{formError}</p>}

          <button
            type="submit"
            disabled={submitting || !selectedReturnId}
            className="w-full h-9 rounded bg-blue-700 hover:bg-blue-800 text-white font-medium disabled:opacity-50"
          >
            {submitting ? "Saving Inspection..." : "Submit QC Inspection"}
          </button>
        </form>
      </DetailDrawer>
    </AppShell>
  );
}
