import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Plus, ShieldAlert, ShieldCheck } from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { DataTable } from "../components/ui/DataTable";
import type { ColumnDef } from "../components/ui/DataTable";
import { DetailDrawer } from "../components/ui/DetailDrawer";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import type { PolicyVersion, PolicyViolation, ReturnPolicy } from "../types/api";
import { formatDateTime, formatNumber, humanizeCode } from "../utils/format";

export function ReturnPolicyPage() {
  const { hasPermission } = useAuth();
  const { options } = useGlobalFilters();
  const canAdmin = hasPermission("policies:admin");

  const [tab, setTab] = useState<"policies" | "violations">("policies");
  const [banner, setBanner] = useState<string | null>(null);

  // Edit / version history drawer
  const [selected, setSelected] = useState<ReturnPolicy | null>(null);
  const [versions, setVersions] = useState<PolicyVersion[]>([]);
  const [editWindow, setEditWindow] = useState(30);
  const [editFee, setEditFee] = useState("0");
  const [changeReason, setChangeReason] = useState("Policy adjustment");

  // Create drawer
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newScope, setNewScope] = useState<"global" | "category" | "product">("global");
  const [newCatId, setNewCatId] = useState("");
  const [newWindow, setNewWindow] = useState(30);
  const [newFee, setNewFee] = useState("0");

  // Eligibility checker
  const [evalProdId, setEvalProdId] = useState("");
  const [evalDays, setEvalDays] = useState(14);
  const [evalRes, setEvalRes] = useState("refund");
  const [evalOut, setEvalOut] = useState<Record<string, unknown> | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    async () => {
      const [policies, violations] = await Promise.all([
        apiClient.policies.list(),
        apiClient.policies.violations(),
      ]);
      return { policies, violations };
    },
    []
  );

  useEffect(() => {
    if (!evalProdId && options?.products[0]) {
      setEvalProdId(options.products[0].value);
    }
  }, [options, evalProdId]);

  const openPolicyDetail = async (pol: ReturnPolicy) => {
    setSelected(pol);
    setEditWindow(pol.return_window_days);
    setEditFee(String(pol.restocking_fee_pct));
    setVersions([]);
    try {
      const vers = await apiClient.policies.versions(pol.id);
      setVersions(vers);
    } catch {
      // ignore if empty
    }
  };

  const handleUpdatePolicy = async (e: FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      const updated = await apiClient.policies.update(selected.id, {
        return_window_days: editWindow,
        restocking_fee_pct: Number(editFee),
        change_reason: changeReason || "Updated return rules",
      });
      setBanner(`Updated '${updated.name}' to version v${updated.active_version}.`);
      setSelected(null);
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Failed to update policy");
    }
  };

  const handleCreatePolicy = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const created = await apiClient.policies.create({
        name: newName,
        scope: newScope,
        category_id: newScope === "category" ? newCatId || undefined : undefined,
        return_window_days: newWindow,
        restocking_fee_pct: Number(newFee),
      });
      setCreateOpen(false);
      setNewName("");
      setBanner(`Created policy '${created.name}' (v${created.active_version}).`);
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Unable to create policy");
    }
  };

  const handleResolveViolation = async (v: PolicyViolation) => {
    try {
      await apiClient.policies.resolveViolation(v.id);
      setBanner(`Marked violation (${v.violation_type}) resolved.`);
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Unable to resolve violation");
    }
  };

  const handleEvaluate = async (e: FormEvent) => {
    e.preventDefault();
    if (!evalProdId) return;
    const out = await apiClient.policies.evaluate({
      product_id: evalProdId,
      resolution_type: evalRes,
      days_since_delivery: evalDays,
      condition_reported: "opened",
    });
    setEvalOut(out);
  };

  const polCols: ColumnDef<ReturnPolicy>[] = [
    {
      key: "name",
      header: "Policy Name",
      render: (r) => <span className="font-medium text-slate-900">{r.name}</span>,
    },
    {
      key: "scope",
      header: "Scope",
      render: (r) => <span className="capitalize">{r.scope}</span>,
    },
    {
      key: "window",
      header: "Window",
      align: "right",
      render: (r) => `${r.return_window_days} days`,
    },
    {
      key: "fee",
      header: "Restocking Fee",
      align: "right",
      render: (r) => `${Number(r.restocking_fee_pct).toFixed(1)}%`,
    },
    {
      key: "version",
      header: "Version",
      align: "right",
      render: (r) => `v${r.active_version}`,
    },
    {
      key: "active",
      header: "State",
      render: (r) => <StatusBadge value={r.is_active ? "active" : "inactive"} />,
    },
  ];

  const violCols: ColumnDef<PolicyViolation>[] = [
    {
      key: "type",
      header: "Violation Type",
      render: (r) => (
        <span className="font-medium text-slate-900">{humanizeCode(r.violation_type)}</span>
      ),
    },
    {
      key: "severity",
      header: "Severity",
      render: (r) => <StatusBadge value={r.severity} />,
    },
    {
      key: "details",
      header: "Details",
      render: (r) => <p className="max-w-md text-slate-700">{r.details}</p>,
    },
    {
      key: "status",
      header: "Resolution",
      render: (r) => (
        <div className="flex items-center gap-2">
          <StatusBadge value={r.resolved ? "resolved" : "open"} />
          {!r.resolved && canAdmin && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                void handleResolveViolation(r);
              }}
              className="text-[11px] font-medium text-blue-700 hover:underline"
            >
              Resolve
            </button>
          )}
        </div>
      ),
    },
    {
      key: "created",
      header: "Logged",
      render: (r) => formatDateTime(r.created_at),
    },
  ];

  return (
    <AppShell
      title="Return Policy Management"
      subtitle="Configurable return windows, fee schedules, policy version audit trail, & violations"
      actions={
        canAdmin ? (
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800"
          >
            <Plus className="w-3.5 h-3.5" />
            New Return Policy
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

        {/* Policy Eligibility Evaluator */}
        <ChartCard
          title="Eligibility Validator Simulator"
          subtitle="Check whether a return request satisfies active global/category/product policy rules"
        >
          <form onSubmit={handleEvaluate} className="flex flex-wrap items-end gap-3 text-xs">
            <div className="min-w-[200px] flex-1">
              <label htmlFor="ev-prod" className="block text-[11px] font-medium text-slate-500 mb-1">
                Product SKU
              </label>
              <select
                id="ev-prod"
                value={evalProdId}
                onChange={(e) => setEvalProdId(e.target.value)}
                className="w-full h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                {options?.products.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="ev-days" className="block text-[11px] font-medium text-slate-500 mb-1">
                Days Since Delivery
              </label>
              <input
                id="ev-days"
                type="number"
                min={0}
                max={365}
                value={evalDays}
                onChange={(e) => setEvalDays(Number(e.target.value))}
                className="w-28 h-8 px-2.5 border border-slate-200 rounded"
              />
            </div>
            <div>
              <label htmlFor="ev-res" className="block text-[11px] font-medium text-slate-500 mb-1">
                Resolution
              </label>
              <select
                id="ev-res"
                value={evalRes}
                onChange={(e) => setEvalRes(e.target.value)}
                className="h-8 px-2.5 border border-slate-200 rounded bg-white"
              >
                <option value="refund">Refund</option>
                <option value="exchange">Exchange</option>
                <option value="replacement">Replacement</option>
              </select>
            </div>
            <button
              type="submit"
              disabled={!evalProdId}
              className="h-8 px-3.5 rounded bg-slate-900 hover:bg-blue-700 text-white font-medium disabled:opacity-50"
            >
              Validate Eligibility
            </button>
          </form>

          {evalOut && (
            <div className="mt-3 pt-3 border-t border-slate-100 flex items-center gap-3 text-xs">
              {evalOut.eligible ? (
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
              ) : (
                <ShieldAlert className="w-4 h-4 text-rose-600" />
              )}
              <span>
                Applied: <strong>{String(evalOut.applied_policy_name)}</strong> (
                {String(evalOut.return_window_days)}d window, fee{" "}
                {String(evalOut.restocking_fee_pct)}%) —{" "}
                <strong>{evalOut.eligible ? "ELIGIBLE" : "VIOLATION"}</strong>
              </span>
            </div>
          )}
        </ChartCard>

        {loading && <PageLoadingState label="Loading policies and violation logs..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <KpiCard
                label="Configured Policies"
                value={formatNumber(data.policies.length)}
                tone="blue"
              />
              <KpiCard
                label="Active Rules"
                value={formatNumber(data.policies.filter((p) => p.is_active).length)}
                tone="emerald"
              />
              <KpiCard
                label="Logged Violations"
                value={formatNumber(data.violations.length)}
                tone="amber"
              />
              <KpiCard
                label="Open Unresolved Violations"
                value={formatNumber(data.violations.filter((v) => !v.resolved).length)}
                tone="rose"
              />
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setTab("policies")}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                  tab === "policies"
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                Return Policies ({data.policies.length})
              </button>
              <button
                type="button"
                onClick={() => setTab("violations")}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                  tab === "violations"
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                Policy Violations ({data.violations.length})
              </button>
            </div>

            {tab === "policies" ? (
              <DataTable
                rows={data.policies}
                columns={polCols}
                keyExtractor={(r) => r.id}
                onRowClick={(r) => void openPolicyDetail(r)}
              />
            ) : (
              <DataTable
                rows={data.violations}
                columns={violCols}
                keyExtractor={(r) => r.id}
              />
            )}
          </>
        )}
      </div>

      {/* Edit & Version History Drawer */}
      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.name ?? "Policy"}
        subtitle={selected ? `Scope: ${selected.scope} · Version v${selected.active_version}` : undefined}
      >
        {selected && (
          <div className="space-y-5 text-xs">
            {canAdmin && (
              <form onSubmit={handleUpdatePolicy} className="space-y-3 border border-slate-200 rounded-lg p-3.5">
                <p className="font-semibold text-slate-900">Create New Version Revision</p>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="pol-win" className="block text-slate-600 mb-1">
                      Window (Days)
                    </label>
                    <input
                      id="pol-win"
                      type="number"
                      min={0}
                      max={365}
                      value={editWindow}
                      onChange={(e) => setEditWindow(Number(e.target.value))}
                      className="w-full h-8 px-2.5 border border-slate-300 rounded"
                    />
                  </div>
                  <div>
                    <label htmlFor="pol-fee" className="block text-slate-600 mb-1">
                      Restocking Fee (%)
                    </label>
                    <input
                      id="pol-fee"
                      type="number"
                      step="0.5"
                      min={0}
                      max={50}
                      value={editFee}
                      onChange={(e) => setEditFee(e.target.value)}
                      className="w-full h-8 px-2.5 border border-slate-300 rounded"
                    />
                  </div>
                </div>
                <div>
                  <label htmlFor="pol-rsn" className="block text-slate-600 mb-1">
                    Change Audit Reason
                  </label>
                  <input
                    id="pol-rsn"
                    type="text"
                    required
                    minLength={3}
                    value={changeReason}
                    onChange={(e) => setChangeReason(e.target.value)}
                    className="w-full h-8 px-2.5 border border-slate-300 rounded"
                  />
                </div>
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded bg-blue-700 hover:bg-blue-800 text-white font-medium"
                >
                  Save Policy Version
                </button>
              </form>
            )}

            <div>
              <h3 className="font-semibold text-slate-900 mb-2">Policy Version History</h3>
              <div className="border border-slate-200 rounded divide-y divide-slate-100">
                {versions.length === 0 ? (
                  <p className="p-3 text-slate-500">No historical snapshots.</p>
                ) : (
                  versions.map((v) => (
                    <div key={v.id} className="p-2.5 flex justify-between">
                      <div>
                        <p className="font-semibold text-slate-900">v{v.version_number}</p>
                        <p className="text-slate-600">{v.change_reason ?? "Initial version"}</p>
                      </div>
                      <span className="text-slate-500">{formatDateTime(v.created_at)}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}
      </DetailDrawer>

      {/* Create Policy Drawer */}
      <DetailDrawer
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Return Policy"
        subtitle="Configure return windows and restocking policies"
      >
        <form onSubmit={handleCreatePolicy} className="space-y-3.5 text-xs">
          <div>
            <label htmlFor="np-name" className="block font-medium text-slate-700 mb-1">
              Policy Name
            </label>
            <input
              id="np-name"
              type="text"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g. Fragile Goods 14-Day Window"
              className="w-full h-9 px-2.5 border border-slate-300 rounded"
            />
          </div>
          <div>
            <label htmlFor="np-scope" className="block font-medium text-slate-700 mb-1">
              Scope
            </label>
            <select
              id="np-scope"
              value={newScope}
              onChange={(e) => setNewScope(e.target.value as "global" | "category" | "product")}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
            >
              <option value="global">Global Default</option>
              <option value="category">Category Specific</option>
            </select>
          </div>
          {newScope === "category" && (
            <div>
              <label htmlFor="np-cat" className="block font-medium text-slate-700 mb-1">
                Target Category
              </label>
              <select
                id="np-cat"
                value={newCatId}
                onChange={(e) => setNewCatId(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              >
                <option value="">Select category...</option>
                {options?.categories.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="np-win" className="block font-medium text-slate-700 mb-1">
                Window (Days)
              </label>
              <input
                id="np-win"
                type="number"
                value={newWindow}
                onChange={(e) => setNewWindow(Number(e.target.value))}
                className="w-full h-9 px-2.5 border border-slate-300 rounded"
              />
            </div>
            <div>
              <label htmlFor="np-fee" className="block font-medium text-slate-700 mb-1">
                Restocking Fee (%)
              </label>
              <input
                id="np-fee"
                type="number"
                step="0.5"
                value={newFee}
                onChange={(e) => setNewFee(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded"
              />
            </div>
          </div>
          <button
            type="submit"
            className="w-full h-9 rounded bg-blue-700 hover:bg-blue-800 text-white font-medium"
          >
            Create Policy
          </button>
        </form>
      </DetailDrawer>
    </AppShell>
  );
}
