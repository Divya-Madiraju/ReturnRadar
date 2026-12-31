import { useMemo, useState } from "react";
import { Bell, BellRing, CheckCheck, Play, ShieldAlert, Workflow } from "lucide-react";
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
import type { NotificationItem, WorkflowExecutionItem } from "../types/api";
import { formatDateTime, formatNumber, humanizeCode } from "../utils/format";

const AUTOMATION_WORKFLOWS = [
  {
    id: "alert_rules_evaluation",
    label: "Alert Rules Evaluation",
    description:
      "Evaluate 9 operational risk rules (return spikes, defect clusters, delayed refunds, pending QC).",
  },
  {
    id: "automated_return_summary",
    label: "Automated Return Summary",
    description:
      "Compile current portfolio return KPIs, net economic exposure, and top return reasons.",
  },
  {
    id: "risk_investigation_assignment",
    label: "Risk Investigation Assignment",
    description:
      "Score open anomaly clusters and prepare advisory review queues for risk analysts.",
  },
  {
    id: "supplier_quality_digest",
    label: "Supplier Quality Digest",
    description:
      "Audit vendor defect frequencies, batch quality regressions, and inspection pass rates.",
  },
] as const;

export function NotificationsPage() {
  const { hasPermission } = useAuth();
  const canRunMl = hasPermission("ml:run");

  const [tab, setTab] = useState<"alerts" | "workflows">("alerts");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [severityFilter, setSeverityFilter] = useState("");
  const [alertTypeFilter, setAlertTypeFilter] = useState("");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const [selectedAlert, setSelectedAlert] = useState<NotificationItem | null>(null);
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowExecutionItem | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    async () => {
      const [alerts, workflows] = await Promise.all([
        apiClient.notifications.list({
          unread_only: unreadOnly || undefined,
          severity: severityFilter || undefined,
          alert_type: alertTypeFilter || undefined,
        }),
        apiClient.notifications.workflows(),
      ]);
      return { alerts, workflows };
    },
    [unreadOnly, severityFilter, alertTypeFilter]
  );

  const alertTypeOptions = useMemo(() => {
    const base = new Set<string>([
      "high_product_return_rate",
      "return_spike",
      "high_refund_expenditure",
      "supplier_quality",
      "repeated_product_defect",
      "abnormal_return_pattern",
      "pending_inspection",
      "delayed_refund",
      "processing_delay",
    ]);
    for (const item of data?.alerts.items ?? []) {
      base.add(item.alert_type);
    }
    return Array.from(base).sort();
  }, [data]);

  const handleEvaluateRules = async () => {
    setBusyAction("evaluate");
    setBanner(null);
    try {
      const res = await apiClient.notifications.evaluate();
      const created = Number(res.alerts_created ?? 0);
      setBanner(`Alert rules evaluation completed (${created} new alerts created).`);
      reload();
    } catch (err) {
      setBanner(err instanceof ApiError ? err.message : "Failed to evaluate alert rules.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleMarkRead = async (alert: NotificationItem) => {
    setBusyAction(`read-${alert.id}`);
    try {
      await apiClient.notifications.markRead(alert.id);
      if (selectedAlert?.id === alert.id) {
        setSelectedAlert({ ...alert, is_read: true });
      }
      reload();
    } catch (err) {
      setBanner(err instanceof ApiError ? err.message : "Failed to mark alert read.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleMarkAllRead = async () => {
    setBusyAction("read-all");
    setBanner(null);
    try {
      const res = await apiClient.notifications.markAllRead();
      const count = Number(res.marked_read ?? 0);
      setBanner(`Marked ${count} notifications as read.`);
      reload();
    } catch (err) {
      setBanner(err instanceof ApiError ? err.message : "Failed to mark all alerts read.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunWorkflow = async (workflowName: string, label: string) => {
    setBusyAction(`wf-${workflowName}`);
    setBanner(null);
    try {
      const res = await apiClient.notifications.runWorkflow(workflowName);
      const processed = Number(res.items_processed ?? 0);
      setBanner(`Executed workflow "${label}" (${processed} records processed).`);
      reload();
    } catch (err) {
      setBanner(err instanceof ApiError ? err.message : `Failed to run ${label}.`);
    } finally {
      setBusyAction(null);
    }
  };

  if (loading && !data) {
    return (
      <AppShell
        title="Notifications & Automation"
        subtitle="Operational alert feed, 9-rule risk detector, and automated workflow logs"
        showFilterBar={false}
      >
        <PageLoadingState label="Loading notifications and automation logs..." />
      </AppShell>
    );
  }

  if (error || !data) {
    return (
      <AppShell title="Notifications & Automation" showFilterBar={false}>
        <PageErrorState message={error ?? "Unable to load notifications"} onRetry={reload} />
      </AppShell>
    );
  }

  const { alerts, workflows } = data;
  const highCriticalCount =
    Number(alerts.severity_breakdown.critical ?? 0) +
    Number(alerts.severity_breakdown.high ?? 0);

  const alertColumns: ColumnDef<NotificationItem>[] = [
    {
      key: "title",
      header: "Alert",
      sortValue: (r) => r.title,
      render: (r) => (
        <div className="max-w-md">
          <div className="flex items-center gap-2">
            {!r.is_read && <span className="w-2 h-2 rounded-full bg-blue-600 shrink-0" />}
            <span className={`font-medium ${r.is_read ? "text-slate-700" : "text-slate-900"}`}>
              {r.title}
            </span>
          </div>
          <p className="text-[11px] text-slate-500 truncate mt-0.5">{r.message}</p>
        </div>
      ),
    },
    {
      key: "alert_type",
      header: "Rule Category",
      sortValue: (r) => r.alert_type,
      render: (r) => <span className="text-xs text-slate-700">{humanizeCode(r.alert_type)}</span>,
    },
    {
      key: "severity",
      header: "Severity",
      sortValue: (r) => r.severity,
      render: (r) => <StatusBadge value={r.severity} />,
    },
    {
      key: "entity",
      header: "Entity",
      render: (r) => (
        <span className="text-xs font-mono text-slate-600">
          {r.entity_type ? `${humanizeCode(r.entity_type)}${r.entity_id ? ` #${r.entity_id.slice(0, 8)}` : ""}` : "Portfolio"}
        </span>
      ),
    },
    {
      key: "created_at",
      header: "Triggered",
      sortValue: (r) => r.created_at,
      render: (r) => <span className="text-xs text-slate-600">{formatDateTime(r.created_at)}</span>,
    },
    {
      key: "status",
      header: "State",
      sortValue: (r) => (r.is_read ? 1 : 0),
      render: (r) => (
        <StatusBadge value={r.is_read ? "resolved" : "open"} label={r.is_read ? "Read" : "Unread"} />
      ),
    },
    {
      key: "actions",
      header: "Action",
      align: "right",
      render: (r) =>
        r.is_read ? (
          <span className="text-[11px] text-slate-400">Acknowledged</span>
        ) : (
          <button
            type="button"
            disabled={busyAction === `read-${r.id}`}
            onClick={(e) => {
              e.stopPropagation();
              void handleMarkRead(r);
            }}
            className="text-xs text-blue-700 hover:text-blue-900 font-medium disabled:opacity-50"
          >
            Mark Read
          </button>
        ),
    },
  ];

  const workflowColumns: ColumnDef<WorkflowExecutionItem>[] = [
    {
      key: "workflow_name",
      header: "Workflow",
      sortValue: (w) => w.workflow_name,
      render: (w) => (
        <span className="font-medium text-slate-900">{humanizeCode(w.workflow_name)}</span>
      ),
    },
    {
      key: "trigger_type",
      header: "Trigger",
      sortValue: (w) => w.trigger_type,
      render: (w) => <span className="text-xs text-slate-700">{humanizeCode(w.trigger_type)}</span>,
    },
    {
      key: "status",
      header: "Status",
      sortValue: (w) => w.status,
      render: (w) => <StatusBadge value={w.status} />,
    },
    {
      key: "items_processed",
      header: "Records",
      align: "right",
      sortValue: (w) => w.items_processed,
      render: (w) => <span className="tabular-nums font-medium">{formatNumber(w.items_processed)}</span>,
    },
    {
      key: "started_at",
      header: "Executed",
      sortValue: (w) => w.started_at,
      render: (w) => <span className="text-xs text-slate-600">{formatDateTime(w.started_at)}</span>,
    },
  ];

  return (
    <AppShell
      title="Notifications & Automation"
      subtitle="Operational alert feed, 9-rule risk detector, and automated workflow logs"
      showFilterBar={false}
    >
      <div className="space-y-5">
        {banner && (
          <div className="px-4 py-2.5 rounded-lg border border-blue-200 bg-blue-50 text-xs text-blue-900 flex items-center justify-between">
            <span>{banner}</span>
            <button
              type="button"
              onClick={() => setBanner(null)}
              className="text-blue-700 font-medium hover:underline"
            >
              Dismiss
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          <KpiCard
            label="Total Operational Alerts"
            value={formatNumber(alerts.total)}
            tone="blue"
            icon={<Bell className="w-4 h-4" />}
          />
          <KpiCard
            label="Unread Notifications"
            value={formatNumber(alerts.unread_count)}
            tone={alerts.unread_count > 0 ? "amber" : "emerald"}
            hint={alerts.unread_count > 0 ? "Requires triage" : "Inbox clear"}
            icon={<BellRing className="w-4 h-4" />}
          />
          <KpiCard
            label="High & Critical Severity"
            value={formatNumber(highCriticalCount)}
            tone={highCriticalCount > 0 ? "rose" : "default"}
            icon={<ShieldAlert className="w-4 h-4" />}
          />
          <KpiCard
            label="Workflow Executions Logged"
            value={formatNumber(workflows.total)}
            tone="emerald"
            icon={<Workflow className="w-4 h-4" />}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex bg-white border border-slate-200 rounded-lg p-0.5">
            <button
              type="button"
              onClick={() => setTab("alerts")}
              className={`px-3 py-1.5 text-xs font-medium rounded-md ${
                tab === "alerts" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Alert Center ({alerts.total})
            </button>
            <button
              type="button"
              onClick={() => setTab("workflows")}
              className={`px-3 py-1.5 text-xs font-medium rounded-md ${
                tab === "workflows"
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Automation Workflows ({workflows.total})
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busyAction === "read-all" || alerts.unread_count === 0}
              onClick={() => void handleMarkAllRead()}
              className="h-8 px-3 border border-slate-200 bg-white text-slate-700 text-xs font-medium rounded hover:bg-slate-50 inline-flex items-center gap-1.5 disabled:opacity-50"
            >
              <CheckCheck className="w-3.5 h-3.5" />
              Mark All Read
            </button>
            {canRunMl && (
              <button
                type="button"
                disabled={busyAction === "evaluate"}
                onClick={() => void handleEvaluateRules()}
                className="h-8 px-3 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded inline-flex items-center gap-1.5 disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5" />
                {busyAction === "evaluate" ? "Evaluating..." : "Evaluate Alert Rules"}
              </button>
            )}
          </div>
        </div>

        {tab === "alerts" ? (
          <div className="space-y-4">
            <div className="bg-white border border-slate-200 rounded-lg p-3.5 flex flex-wrap items-center gap-3">
              <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={unreadOnly}
                  onChange={(e) => setUnreadOnly(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-600"
                />
                Unread only
              </label>

              <select
                aria-label="Filter by severity"
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
                className="h-8 px-2.5 text-xs border border-slate-200 rounded bg-white text-slate-700"
              >
                <option value="">All Severities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>

              <select
                aria-label="Filter by alert type"
                value={alertTypeFilter}
                onChange={(e) => setAlertTypeFilter(e.target.value)}
                className="h-8 px-2.5 text-xs border border-slate-200 rounded bg-white text-slate-700"
              >
                <option value="">All Rule Categories</option>
                {alertTypeOptions.map((t) => (
                  <option key={t} value={t}>
                    {humanizeCode(t)}
                  </option>
                ))}
              </select>
            </div>

            <DataTable
              rows={alerts.items}
              columns={alertColumns}
              keyExtractor={(r) => r.id}
              onRowClick={(r) => setSelectedAlert(r)}
              searchPlaceholder="Search alerts by title or detail..."
              searchFilter={(r, q) =>
                r.title.toLowerCase().includes(q) ||
                r.message.toLowerCase().includes(q) ||
                r.alert_type.toLowerCase().includes(q)
              }
              emptyMessage="No alerts match the selected filters."
            />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {AUTOMATION_WORKFLOWS.map((wf) => (
                <div
                  key={wf.id}
                  className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">{wf.label}</h3>
                      <span className="text-[11px] font-mono text-slate-500">{wf.id}</span>
                    </div>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">{wf.description}</p>
                  </div>
                  <div className="flex justify-end">
                    {canRunMl ? (
                      <button
                        type="button"
                        disabled={busyAction === `wf-${wf.id}`}
                        onClick={() => void handleRunWorkflow(wf.id, wf.label)}
                        className="h-8 px-3 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded inline-flex items-center gap-1.5 disabled:opacity-50"
                      >
                        <Play className="w-3.5 h-3.5" />
                        {busyAction === `wf-${wf.id}` ? "Running..." : "Run Workflow"}
                      </button>
                    ) : (
                      <span className="text-[11px] text-slate-400">Requires ml:run permission</span>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <DataTable
              rows={workflows.items}
              columns={workflowColumns}
              keyExtractor={(w) => w.id}
              onRowClick={(w) => setSelectedWorkflow(w)}
              searchPlaceholder="Filter workflow history..."
              searchFilter={(w, q) =>
                w.workflow_name.toLowerCase().includes(q) || w.status.toLowerCase().includes(q)
              }
              emptyMessage="No workflow executions recorded yet."
            />
          </div>
        )}
      </div>

      <DetailDrawer
        open={Boolean(selectedAlert)}
        onClose={() => setSelectedAlert(null)}
        title={selectedAlert?.title ?? ""}
        subtitle={selectedAlert ? humanizeCode(selectedAlert.alert_type) : undefined}
      >
        {selectedAlert && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center gap-2">
              <StatusBadge value={selectedAlert.severity} />
              <StatusBadge
                value={selectedAlert.is_read ? "resolved" : "open"}
                label={selectedAlert.is_read ? "Read" : "Unread"}
              />
              <span className="text-slate-500 ml-auto">{formatDateTime(selectedAlert.created_at)}</span>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded p-3 text-slate-800 leading-relaxed">
              {selectedAlert.message}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="border border-slate-200 rounded p-2.5">
                <p className="text-slate-500">Entity Type</p>
                <p className="font-medium text-slate-900 mt-0.5">
                  {selectedAlert.entity_type ? humanizeCode(selectedAlert.entity_type) : "Portfolio"}
                </p>
              </div>
              <div className="border border-slate-200 rounded p-2.5">
                <p className="text-slate-500">Entity ID</p>
                <p className="font-mono text-slate-900 mt-0.5 break-all">
                  {selectedAlert.entity_id ?? "—"}
                </p>
              </div>
            </div>

            {!selectedAlert.is_read && (
              <button
                type="button"
                disabled={busyAction === `read-${selectedAlert.id}`}
                onClick={() => void handleMarkRead(selectedAlert)}
                className="w-full h-9 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded disabled:opacity-50"
              >
                Mark Notification as Read
              </button>
            )}
          </div>
        )}
      </DetailDrawer>

      <DetailDrawer
        open={Boolean(selectedWorkflow)}
        onClose={() => setSelectedWorkflow(null)}
        title={selectedWorkflow ? humanizeCode(selectedWorkflow.workflow_name) : ""}
        subtitle={selectedWorkflow ? `Execution #${selectedWorkflow.id.slice(0, 8)}` : undefined}
      >
        {selectedWorkflow && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <StatusBadge value={selectedWorkflow.status} />
              <span className="text-slate-500">
                Trigger: {humanizeCode(selectedWorkflow.trigger_type)}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="border border-slate-200 rounded p-2.5">
                <p className="text-slate-500">Started</p>
                <p className="font-medium text-slate-900 mt-0.5">
                  {formatDateTime(selectedWorkflow.started_at)}
                </p>
              </div>
              <div className="border border-slate-200 rounded p-2.5">
                <p className="text-slate-500">Records Processed</p>
                <p className="font-medium text-slate-900 mt-0.5 tabular-nums">
                  {formatNumber(selectedWorkflow.items_processed)}
                </p>
              </div>
            </div>
            <div>
              <p className="text-slate-500 mb-1.5 font-medium">Execution Summary Payload</p>
              <pre className="bg-slate-900 text-slate-100 rounded p-3 overflow-x-auto text-[11px] leading-relaxed">
                {JSON.stringify(selectedWorkflow.summary ?? {}, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </DetailDrawer>
    </AppShell>
  );
}
