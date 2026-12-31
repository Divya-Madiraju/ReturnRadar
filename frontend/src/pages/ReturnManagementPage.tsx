import { useState } from "react";
import type { FormEvent } from "react";
import { Plus, RefreshCw } from "lucide-react";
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
import type { OrderItemRecord, ReturnRequest } from "../types/api";
import { formatCurrency, formatDateTime, formatNumber, humanizeCode } from "../utils/format";

const RETURN_STATUSES = [
  "Requested",
  "Under Review",
  "Approved",
  "Rejected",
  "Pickup Scheduled",
  "In Transit",
  "Received",
  "Inspection Pending",
  "Refund Processing",
  "Completed",
];

const ALLOWED_TRANSITIONS: Record<string, string[]> = {
  Requested: ["Under Review", "Approved", "Rejected"],
  "Under Review": ["Approved", "Rejected"],
  Approved: ["Pickup Scheduled", "Received", "Refund Processing", "Rejected"],
  Rejected: ["Completed"],
  "Pickup Scheduled": ["In Transit", "Received"],
  "In Transit": ["Received"],
  Received: ["Inspection Pending", "Refund Processing", "Completed"],
  "Inspection Pending": ["Refund Processing", "Completed", "Rejected"],
  "Refund Processing": ["Completed"],
  Completed: [],
};

export function ReturnManagementPage() {
  const { hasPermission } = useAuth();
  const [statusFilter, setStatusFilter] = useState("");
  const [searchFilter, setSearchFilter] = useState("");
  const [selected, setSelected] = useState<ReturnRequest | null>(null);
  const [transitionNote, setTransitionNote] = useState("");
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);

  // Create Return modal/drawer state
  const [createOpen, setCreateOpen] = useState(false);
  const [orders, setOrders] = useState<OrderItemRecord[]>([]);
  const [reasons, setReasons] = useState<Array<{ id: string; code: string; name: string }>>([]);
  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [selectedReasonCode, setSelectedReasonCode] = useState("defective_product");
  const [resolutionType, setResolutionType] = useState<"refund" | "exchange" | "replacement">(
    "refund"
  );
  const [conditionReported, setConditionReported] = useState("opened");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data, loading, error, reload } = useAsyncData(
    () =>
      apiClient.returns.list({
        limit: 100,
        status: statusFilter || undefined,
        search: searchFilter || undefined,
      }),
    [statusFilter, searchFilter]
  );

  const openCreateDrawer = async () => {
    setCreateOpen(true);
    setActionErr(null);
    try {
      const [ordRes, rsnRes] = await Promise.all([
        apiClient.orders.list({ limit: 25 }),
        apiClient.catalog.reasons(),
      ]);
      setOrders(ordRes.items);
      setReasons(rsnRes);
      if (ordRes.items[0] && !selectedOrderId) {
        setSelectedOrderId(ordRes.items[0].id);
      }
      if (rsnRes[0]) {
        setSelectedReasonCode(rsnRes[0].code);
      }
    } catch (err: unknown) {
      setActionErr(err instanceof Error ? err.message : "Failed to load orders/reasons");
    }
  };

  const handleCreateReturn = async (e: FormEvent) => {
    e.preventDefault();
    const order = orders.find((o) => o.id === selectedOrderId);
    if (!order || !order.items[0]) return;
    setSubmitting(true);
    setActionErr(null);
    try {
      const created = await apiClient.returns.create({
        order_id: order.id,
        primary_reason_code: selectedReasonCode,
        resolution_type: resolutionType,
        notes: notes || undefined,
        items: [
          {
            order_item_id: order.items[0].id,
            reason_code: selectedReasonCode,
            quantity: 1,
            condition_reported: conditionReported,
          },
        ],
      });
      setCreateOpen(false);
      setNotes("");
      setSelected(created);
      setActionMsg(`Registered ${created.return_number}`);
      reload();
    } catch (err: unknown) {
      setActionErr(err instanceof ApiError ? err.message : "Unable to register return");
    } finally {
      setSubmitting(false);
    }
  };

  const handleTransition = async (targetStatus: string) => {
    if (!selected) return;
    setActionErr(null);
    setActionMsg(null);
    try {
      const updated = await apiClient.returns.transition(
        selected.id,
        targetStatus,
        transitionNote || undefined
      );
      setSelected(updated);
      setTransitionNote("");
      setActionMsg(`Updated status to ${updated.status}`);
      reload();
    } catch (err: unknown) {
      setActionErr(err instanceof ApiError ? err.message : "Transition rejected");
    }
  };

  const handleProcessRefund = async () => {
    if (!selected) return;
    setActionErr(null);
    try {
      const rfd = await apiClient.returns.processRefund(selected.id, {
        refund_method: "original_payment",
      });
      setActionMsg(`Processed refund ${rfd.reference_number} (${formatCurrency(rfd.amount)})`);
      const fresh = await apiClient.returns.detail(selected.id);
      setSelected(fresh);
      reload();
    } catch (err: unknown) {
      setActionErr(err instanceof ApiError ? err.message : "Refund failed");
    }
  };

  const rows = data?.items ?? [];
  const openCount = rows.filter((r) => !["Completed", "Rejected"].includes(r.status)).length;
  const eligiblePct = rows.length
    ? (rows.filter((r) => r.policy_eligible).length / rows.length) * 100
    : 0;
  const withHours = rows.filter((r) => r.processing_hours != null);
  const avgHours = withHours.length
    ? withHours.reduce((s, r) => s + Number(r.processing_hours ?? 0), 0) / withHours.length
    : 0;

  const columns: ColumnDef<ReturnRequest>[] = [
    {
      key: "return_number",
      header: "RMA Number",
      sortValue: (r) => r.return_number,
      render: (r) => <span className="font-mono font-medium text-slate-900">{r.return_number}</span>,
    },
    {
      key: "status",
      header: "Workflow Status",
      sortValue: (r) => r.status,
      render: (r) => <StatusBadge value={r.status} />,
    },
    {
      key: "resolution",
      header: "Resolution",
      render: (r) => <span className="capitalize">{r.resolution_type}</span>,
    },
    {
      key: "policy",
      header: "Policy Check",
      render: (r) => (
        <StatusBadge
          value={r.policy_eligible ? "approved" : "warning"}
          label={r.policy_eligible ? "Eligible" : "Override/Violation"}
        />
      ),
    },
    {
      key: "items",
      header: "Value",
      align: "right",
      sortValue: (r) =>
        r.items.reduce((acc, it) => acc + Number(it.unit_price) * it.quantity, 0),
      render: (r) =>
        formatCurrency(
          r.items.reduce((acc, it) => acc + Number(it.unit_price) * it.quantity, 0)
        ),
    },
    {
      key: "requested_at",
      header: "Requested",
      sortValue: (r) => r.requested_at,
      render: (r) => formatDateTime(r.requested_at),
    },
  ];

  const nextStatuses = selected ? ALLOWED_TRANSITIONS[selected.status] ?? [] : [];

  return (
    <AppShell
      title="Return Management"
      subtitle="10-stage RMA lifecycle tracking, policy validation, refunds, and resolutions"
      actions={
        <div className="flex items-center gap-2">
          {hasPermission("returns:write") && (
            <button
              type="button"
              onClick={() => void openCreateDrawer()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800"
            >
              <Plus className="w-3.5 h-3.5" />
              Register Return
            </button>
          )}
          <button
            type="button"
            onClick={reload}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      }
    >
      <div className="space-y-5">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <KpiCard label="Total RMAs (Loaded)" value={formatNumber(data?.total ?? 0)} tone="blue" />
          <KpiCard label="Active Open Queue" value={formatNumber(openCount)} tone="amber" />
          <KpiCard
            label="Policy Eligible Rate"
            value={`${eligiblePct.toFixed(1)}%`}
            tone="emerald"
          />
          <KpiCard label="Avg Resolution Time" value={`${avgHours.toFixed(1)} hrs`} />
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-3 flex flex-wrap items-center gap-3 shadow-sm">
          <div className="w-52">
            <label htmlFor="rma-status-flt" className="sr-only">
              Filter by status
            </label>
            <select
              id="rma-status-flt"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full h-8 px-2.5 text-xs border border-slate-200 rounded bg-white"
            >
              <option value="">All 10 Workflow Statuses</option>
              {RETURN_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>
          <input
            type="search"
            value={searchFilter}
            onChange={(e) => setSearchFilter(e.target.value)}
            placeholder="Search RMA number..."
            className="h-8 px-3 text-xs border border-slate-200 rounded w-64"
          />
          {actionMsg && (
            <span className="text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded">
              {actionMsg}
            </span>
          )}
        </div>

        {loading && <PageLoadingState label="Loading return requests..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <DataTable
            rows={rows}
            columns={columns}
            keyExtractor={(r) => r.id}
            onRowClick={(r) => {
              setSelected(r);
              setActionErr(null);
            }}
          />
        )}
      </div>

      {/* Return Detail & Lifecycle Action Drawer */}
      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.return_number ?? "Return Detail"}
        subtitle={selected ? `Resolution: ${humanizeCode(selected.resolution_type)}` : undefined}
      >
        {selected && (
          <div className="space-y-5 text-xs">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 border border-slate-200 rounded-lg p-3">
              <div>
                <p className="text-slate-500">Current Status</p>
                <div className="mt-1">
                  <StatusBadge value={selected.status} />
                </div>
              </div>
              <div>
                <p className="text-slate-500">Policy Eligibility</p>
                <p className="font-semibold text-slate-900 mt-1">
                  {selected.policy_eligible ? "Within Policy Window" : "Requires Override"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Requested At</p>
                <p className="font-medium text-slate-800 mt-1">
                  {formatDateTime(selected.requested_at)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Processing Duration</p>
                <p className="font-medium text-slate-800 mt-1">
                  {selected.processing_hours ? `${selected.processing_hours} hrs` : "In progress"}
                </p>
              </div>
            </div>

            {actionErr && (
              <p className="text-rose-700 bg-rose-50 border border-rose-200 rounded px-3 py-2">
                {actionErr}
              </p>
            )}

            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Returned Items</h3>
              <div className="border border-slate-200 rounded divide-y divide-slate-100">
                {selected.items.map((it) => (
                  <div key={it.id} className="p-2.5 flex items-center justify-between">
                    <div>
                      <p className="font-medium text-slate-800">
                        Qty {it.quantity} — Condition: {humanizeCode(it.condition_reported)}
                      </p>
                      <p className="text-slate-500">
                        Batch: {it.batch_code ?? "N/A"} | Restocked: {it.restocked_qty}
                      </p>
                    </div>
                    <div className="text-right tabular-nums">
                      <p className="font-semibold text-slate-900">{formatCurrency(it.unit_price)}</p>
                      <p className="text-emerald-700">
                        Recovery: {formatCurrency(it.recovery_value)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {hasPermission("returns:approve") && nextStatuses.length > 0 && (
              <div className="border border-slate-200 rounded-lg p-3 space-y-2.5">
                <h3 className="font-semibold text-slate-900">Advance Lifecycle Stage</h3>
                <input
                  type="text"
                  value={transitionNote}
                  onChange={(e) => setTransitionNote(e.target.value)}
                  placeholder="Optional operational note..."
                  className="w-full h-8 px-2.5 border border-slate-200 rounded"
                />
                <div className="flex flex-wrap gap-2">
                  {nextStatuses.map((target) => (
                    <button
                      key={target}
                      type="button"
                      onClick={() => void handleTransition(target)}
                      className="px-2.5 py-1.5 rounded bg-slate-900 text-white hover:bg-blue-700 font-medium"
                    >
                      Move to {target}
                    </button>
                  ))}
                  {selected.resolution_type === "refund" &&
                    ["Approved", "Received", "Inspection Pending", "Refund Processing"].includes(
                      selected.status
                    ) && (
                      <button
                        type="button"
                        onClick={() => void handleProcessRefund()}
                        className="px-2.5 py-1.5 rounded bg-emerald-700 text-white hover:bg-emerald-800 font-medium"
                      >
                        Process Refund
                      </button>
                    )}
                </div>
              </div>
            )}

            {selected.status_history && selected.status_history.length > 0 && (
              <div>
                <h3 className="font-semibold text-slate-900 mb-2">Return History Timeline</h3>
                <ol className="space-y-2 border-l-2 border-slate-200 pl-3">
                  {selected.status_history.map((ev, idx) => (
                    <li key={idx}>
                      <p className="font-medium text-slate-800">
                        {String(ev.to_status ?? ev.status ?? "Event")}
                      </p>
                      <p className="text-slate-500">
                        {String(ev.actor ?? "")} {ev.note ? `— ${String(ev.note)}` : ""}
                      </p>
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </div>
        )}
      </DetailDrawer>

      {/* Create New Return Request Drawer */}
      <DetailDrawer
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Register New Return Request"
        subtitle="Creates an RMA validated against active category/product return policies"
      >
        <form onSubmit={handleCreateReturn} className="space-y-4 text-xs">
          <div>
            <label htmlFor="new-ord" className="block font-medium text-slate-700 mb-1">
              Order Reference
            </label>
            <select
              id="new-ord"
              value={selectedOrderId}
              onChange={(e) => setSelectedOrderId(e.target.value)}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              required
            >
              {orders.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.order_number} ({formatCurrency(o.total_amount)} — {o.sales_channel})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="new-rsn" className="block font-medium text-slate-700 mb-1">
              Return Reason
            </label>
            <select
              id="new-rsn"
              value={selectedReasonCode}
              onChange={(e) => setSelectedReasonCode(e.target.value)}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
            >
              {reasons.map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="new-res" className="block font-medium text-slate-700 mb-1">
                Resolution Type
              </label>
              <select
                id="new-res"
                value={resolutionType}
                onChange={(e) =>
                  setResolutionType(e.target.value as "refund" | "exchange" | "replacement")
                }
                className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              >
                <option value="refund">Refund</option>
                <option value="replacement">Replacement</option>
                <option value="exchange">Exchange</option>
              </select>
            </div>
            <div>
              <label htmlFor="new-cond" className="block font-medium text-slate-700 mb-1">
                Reported Condition
              </label>
              <select
                id="new-cond"
                value={conditionReported}
                onChange={(e) => setConditionReported(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              >
                <option value="unopened">Unopened</option>
                <option value="opened">Opened</option>
                <option value="damaged">Damaged</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="new-notes" className="block font-medium text-slate-700 mb-1">
              Notes
            </label>
            <textarea
              id="new-notes"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full p-2.5 border border-slate-300 rounded"
              placeholder="Optional customer issue summary..."
            />
          </div>

          {actionErr && (
            <p className="text-rose-700 bg-rose-50 border border-rose-200 rounded px-3 py-2">
              {actionErr}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting || !selectedOrderId}
            className="w-full h-9 rounded bg-blue-700 hover:bg-blue-800 text-white font-medium disabled:opacity-50"
          >
            {submitting ? "Submitting RMA..." : "Create Return Request"}
          </button>
        </form>
      </DetailDrawer>
    </AppShell>
  );
}
