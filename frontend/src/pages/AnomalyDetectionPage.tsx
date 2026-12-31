import { useState } from "react";
import { Radar, ShieldAlert } from "lucide-react";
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
import type { AnomalyRecordItem, RiskAssessmentItem } from "../types/api";
import { formatDateTime, formatNumber, humanizeCode } from "../utils/format";

export function AnomalyDetectionPage() {
  const { hasPermission } = useAuth();
  const canInvestigate = hasPermission("risk:investigate");
  const canScan = hasPermission("ml:run");

  const [activeTab, setActiveTab] = useState<"anomalies" | "risk">("anomalies");
  const [sevFilter, setSevFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [scanning, setScanning] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  const [selectedAnomaly, setSelectedAnomaly] = useState<AnomalyRecordItem | null>(null);
  const [triageNotes, setTriageNotes] = useState("");
  const [selectedRisk, setSelectedRisk] = useState<RiskAssessmentItem | null>(null);
  const [riskNotes, setRiskNotes] = useState("");

  const { data, loading, error, reload } = useAsyncData(
    async () => {
      const [anomRes, riskRes] = await Promise.all([
        apiClient.anomalies.list({
          severity: sevFilter || undefined,
          status: statusFilter || undefined,
        }),
        canInvestigate ? apiClient.risk.list() : Promise.resolve(null),
      ]);
      return { anomRes, riskRes };
    },
    [sevFilter, statusFilter, canInvestigate]
  );

  const handleRunScan = async () => {
    setScanning(true);
    setBanner(null);
    try {
      const [aScan, rScan] = await Promise.all([
        apiClient.anomalies.scan(),
        canInvestigate ? apiClient.risk.scan() : Promise.resolve(null),
      ]);
      setBanner(
        `Scan completed: ${String(aScan.anomalies_detected_or_updated ?? 0)} anomalies updated` +
          (rScan ? `, ${String(rScan.assessments_flagged ?? 0)} risk cases evaluated.` : ".")
      );
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Scan failed");
    } finally {
      setScanning(false);
    }
  };

  const handleAnomalyStatus = async (nextStatus: string) => {
    if (!selectedAnomaly) return;
    try {
      await apiClient.anomalies.updateStatus(
        selectedAnomaly.id,
        nextStatus,
        triageNotes || undefined
      );
      setBanner(`Anomaly updated to ${nextStatus}.`);
      setSelectedAnomaly(null);
      setTriageNotes("");
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Update failed");
    }
  };

  const handleRiskStatus = async (nextStatus: string) => {
    if (!selectedRisk) return;
    try {
      await apiClient.risk.update(selectedRisk.id, nextStatus, riskNotes || undefined);
      setBanner(`Investigation updated to ${humanizeCode(nextStatus)}.`);
      setSelectedRisk(null);
      setRiskNotes("");
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Update failed");
    }
  };

  const anomCols: ColumnDef<AnomalyRecordItem>[] = [
    {
      key: "type",
      header: "Anomaly Type",
      sortValue: (r) => r.anomaly_type,
      render: (r) => (
        <span className="font-medium text-slate-900">{humanizeCode(r.anomaly_type)}</span>
      ),
    },
    {
      key: "severity",
      header: "Severity",
      sortValue: (r) => r.severity,
      render: (r) => <StatusBadge value={r.severity} />,
    },
    {
      key: "score",
      header: "Score",
      align: "right",
      sortValue: (r) => r.anomaly_score,
      render: (r) => r.anomaly_score.toFixed(2),
    },
    {
      key: "observed",
      header: "Observed vs Expected",
      align: "right",
      render: (r) =>
        `${r.observed_value ?? "—"} / ${r.expected_value ?? "—"}`,
    },
    {
      key: "status",
      header: "Triage Status",
      render: (r) => <StatusBadge value={r.status} />,
    },
    {
      key: "detected",
      header: "Detected",
      sortValue: (r) => r.detected_at,
      render: (r) => formatDateTime(r.detected_at),
    },
  ];

  const riskCols: ColumnDef<RiskAssessmentItem>[] = [
    {
      key: "subject",
      header: "Subject",
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.subject.label}</p>
          <p className="text-[11px] text-slate-500 capitalize">
            {r.subject_type} {r.subject.email ? `· ${r.subject.email}` : ""}
          </p>
        </div>
      ),
    },
    {
      key: "score",
      header: "Risk Score",
      align: "right",
      sortValue: (r) => r.risk_score,
      render: (r) => <span className="font-semibold">{r.risk_score.toFixed(1)} / 100</span>,
    },
    {
      key: "tier",
      header: "Risk Tier",
      render: (r) => <StatusBadge value={r.risk_tier} />,
    },
    {
      key: "signals",
      header: "Primary Signals",
      render: (r) => r.signals.map((s) => humanizeCode(s.signal)).slice(0, 2).join(", "),
    },
    {
      key: "inv",
      header: "Investigation",
      render: (r) => <StatusBadge value={r.investigation_status} />,
    },
  ];

  return (
    <AppShell
      title="Anomaly Detection"
      subtitle="Statistical spike alerts, IsolationForest batch anomalies, and explainable risk review"
      actions={
        canScan ? (
          <button
            type="button"
            disabled={scanning}
            onClick={() => void handleRunScan()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800 disabled:opacity-50"
          >
            <Radar className="w-3.5 h-3.5" />
            {scanning ? "Scanning Telemetry..." : "Run Anomaly & Risk Scan"}
          </button>
        ) : undefined
      }
    >
      <div className="space-y-5">
        {banner && (
          <div className="text-xs font-medium text-blue-900 bg-blue-50 border border-blue-200 rounded-lg px-4 py-2.5">
            {banner}
          </div>
        )}

        {loading && <PageLoadingState label="Loading anomaly and risk telemetry..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <KpiCard
                label="Total Anomalies"
                value={formatNumber(data.anomRes.all_count)}
                tone="blue"
              />
              <KpiCard
                label="Open Unresolved Alerts"
                value={formatNumber(data.anomRes.open_count)}
                tone="amber"
              />
              <KpiCard
                label="Critical / High Alerts"
                value={formatNumber(
                  (data.anomRes.severity_breakdown.critical ?? 0) +
                    (data.anomRes.severity_breakdown.high ?? 0)
                )}
                tone="rose"
              />
              <KpiCard
                label="Risk Cases Tracked"
                value={formatNumber(data.riskRes?.all_count ?? 0)}
                hint="Advisory human review"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setActiveTab("anomalies")}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    activeTab === "anomalies"
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  Statistical & ML Anomalies ({data.anomRes.total})
                </button>
                {canInvestigate && data.riskRes && (
                  <button
                    type="button"
                    onClick={() => setActiveTab("risk")}
                    className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                      activeTab === "risk"
                        ? "bg-slate-900 text-white border-slate-900"
                        : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    Fraud Risk Investigations ({data.riskRes.total})
                  </button>
                )}
              </div>

              {activeTab === "anomalies" && (
                <div className="flex gap-2 text-xs">
                  <select
                    aria-label="Filter Severity"
                    value={sevFilter}
                    onChange={(e) => setSevFilter(e.target.value)}
                    className="h-8 px-2.5 border border-slate-200 rounded bg-white"
                  >
                    <option value="">All Severities</option>
                    <option value="critical">Critical</option>
                    <option value="high">High</option>
                    <option value="medium">Medium</option>
                  </select>
                  <select
                    aria-label="Filter Triage Status"
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="h-8 px-2.5 border border-slate-200 rounded bg-white"
                  >
                    <option value="">All Statuses</option>
                    <option value="open">Open</option>
                    <option value="acknowledged">Acknowledged</option>
                    <option value="investigating">Investigating</option>
                    <option value="resolved">Resolved</option>
                    <option value="dismissed">Dismissed</option>
                  </select>
                </div>
              )}
            </div>

            {activeTab === "anomalies" && (
              <DataTable
                rows={data.anomRes.items}
                columns={anomCols}
                keyExtractor={(r) => r.id}
                onRowClick={(r) => setSelectedAnomaly(r)}
                searchFilter={(r, q) =>
                  r.explanation.toLowerCase().includes(q) ||
                  r.anomaly_type.toLowerCase().includes(q)
                }
                searchPlaceholder="Search anomaly explanations..."
              />
            )}

            {activeTab === "risk" && data.riskRes && (
              <div className="space-y-3">
                <div className="bg-amber-50 border border-amber-200 rounded-lg px-4 py-2.5 flex items-center gap-2 text-xs text-amber-900">
                  <ShieldAlert className="w-4 h-4 shrink-0" />
                  <span>
                    Non-Punitive Investigation Queue: signals are strictly advisory and never
                    automatically accuse, penalize, or restrict customers.
                  </span>
                </div>
                <DataTable
                  rows={data.riskRes.items}
                  columns={riskCols}
                  keyExtractor={(r) => r.id}
                  onRowClick={(r) => {
                    setSelectedRisk(r);
                    setRiskNotes(r.resolution_notes ?? "");
                  }}
                />
              </div>
            )}
          </>
        )}
      </div>

      {/* Anomaly Triage Drawer */}
      <DetailDrawer
        open={Boolean(selectedAnomaly)}
        onClose={() => setSelectedAnomaly(null)}
        title={selectedAnomaly ? humanizeCode(selectedAnomaly.anomaly_type) : "Anomaly"}
        subtitle={selectedAnomaly ? `Score: ${selectedAnomaly.anomaly_score}` : undefined}
      >
        {selectedAnomaly && (
          <div className="space-y-4 text-xs">
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
              <div className="flex items-center justify-between mb-2">
                <StatusBadge value={selectedAnomaly.severity} />
                <StatusBadge value={selectedAnomaly.status} />
              </div>
              <p className="text-slate-800">{selectedAnomaly.explanation}</p>
            </div>

            {canInvestigate && (
              <div className="space-y-2.5 border border-slate-200 rounded-lg p-3">
                <label htmlFor="anom-notes" className="block font-semibold text-slate-900">
                  Analyst Investigation Notes
                </label>
                <textarea
                  id="anom-notes"
                  rows={3}
                  value={triageNotes}
                  onChange={(e) => setTriageNotes(e.target.value)}
                  className="w-full p-2 border border-slate-200 rounded"
                  placeholder="Document findings or escalation steps..."
                />
                <div className="flex flex-wrap gap-2">
                  {(["acknowledged", "investigating", "resolved", "dismissed"] as const).map(
                    (st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => void handleAnomalyStatus(st)}
                        className="px-2.5 py-1.5 rounded bg-slate-900 hover:bg-blue-700 text-white capitalize font-medium"
                      >
                        Mark {st}
                      </button>
                    )
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </DetailDrawer>

      {/* Advisory Risk Investigation Drawer */}
      <DetailDrawer
        open={Boolean(selectedRisk)}
        onClose={() => setSelectedRisk(null)}
        title={selectedRisk?.subject.label ?? "Investigation Record"}
        subtitle={
          selectedRisk ? `${humanizeCode(selectedRisk.subject_type)} risk ${selectedRisk.risk_score}/100` : undefined
        }
      >
        {selectedRisk && (
          <div className="space-y-4 text-xs">
            <p className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-slate-800">
              {selectedRisk.explanation}
            </p>
            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Contributing Signals</h3>
              <div className="border border-slate-200 rounded divide-y divide-slate-100">
                {selectedRisk.signals.map((s) => (
                  <div key={s.signal} className="p-2.5">
                    <div className="flex justify-between font-medium text-slate-900">
                      <span>{humanizeCode(s.signal)}</span>
                      <span>Weight: +{s.weight}</span>
                    </div>
                    <p className="text-slate-600 mt-0.5">{s.detail}</p>
                  </div>
                ))}
              </div>
            </div>
            {canInvestigate && (
              <div className="space-y-2 border border-slate-200 rounded-lg p-3">
                <label htmlFor="risk-notes" className="block font-semibold text-slate-900">
                  Resolution Notes
                </label>
                <textarea
                  id="risk-notes"
                  rows={3}
                  value={riskNotes}
                  onChange={(e) => setRiskNotes(e.target.value)}
                  className="w-full p-2 border border-slate-200 rounded"
                />
                <div className="flex flex-wrap gap-2">
                  {(["under_review", "resolved", "dismissed"] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => void handleRiskStatus(st)}
                      className="px-2.5 py-1.5 rounded bg-slate-900 hover:bg-blue-700 text-white font-medium"
                    >
                      Set {humanizeCode(st)}
                    </button>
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
