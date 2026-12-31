import { useState } from "react";
import type { FormEvent } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { RefreshCw, Truck } from "lucide-react";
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
import { useAsyncData } from "../hooks/useAsyncData";
import type { ReturnRequest, ShipmentItem, WarehouseItem } from "../types/api";
import { formatCurrency, formatDateTime, formatNumber, formatPct } from "../utils/format";

export function ReturnLogisticsPage() {
  const { hasPermission } = useAuth();
  const canLogistics = hasPermission("logistics:write");

  const [selected, setSelected] = useState<ShipmentItem | null>(null);
  const [failReason, setFailReason] = useState("");
  const [banner, setBanner] = useState<string | null>(null);

  // Schedule pickup drawer
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [rmas, setRmas] = useState<ReturnRequest[]>([]);
  const [warehouses, setWarehouses] = useState<WarehouseItem[]>([]);
  const [returnId, setReturnId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [courier, setCourier] = useState("FastShip");
  const [shippingCost, setShippingCost] = useState("8.50");
  const [reverseCost, setReverseCost] = useState("4.00");
  const [submitting, setSubmitting] = useState(false);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.logistics.overview(),
    []
  );

  const openSchedule = async () => {
    setScheduleOpen(true);
    try {
      const [retRes, whRes] = await Promise.all([
        apiClient.returns.list({ limit: 35 }),
        apiClient.catalog.warehouses(),
      ]);
      setRmas(retRes.items);
      setWarehouses(whRes);
      if (retRes.items[0]) setReturnId(retRes.items[0].id);
      if (whRes[0]) setWarehouseId(whRes[0].id);
    } catch {
      // keep state empty on error
    }
  };

  const handleSchedule = async (e: FormEvent) => {
    e.preventDefault();
    if (!returnId) return;
    setSubmitting(true);
    try {
      const created = await apiClient.logistics.createShipment({
        return_request_id: returnId,
        warehouse_id: warehouseId || undefined,
        courier,
        shipping_cost: Number(shippingCost),
        reverse_logistics_cost: Number(reverseCost),
      });
      setScheduleOpen(false);
      setBanner(`Scheduled reverse pickup ${String(created.tracking_number ?? "")}.`);
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Unable to schedule pickup");
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusChange = async (nextStatus: string) => {
    if (!selected) return;
    try {
      await apiClient.logistics.updateStatus(
        selected.id,
        nextStatus,
        nextStatus === "pickup_failed" ? failReason || "Customer unavailable" : undefined
      );
      setBanner(`Shipment ${selected.tracking_number} updated to ${nextStatus}.`);
      setSelected(null);
      setFailReason("");
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Status update failed");
    }
  };

  const shipCols: ColumnDef<ShipmentItem>[] = [
    {
      key: "tracking",
      header: "Tracking #",
      sortValue: (r) => r.tracking_number,
      render: (r) => (
        <span className="font-mono font-medium text-slate-900">{r.tracking_number}</span>
      ),
    },
    {
      key: "courier",
      header: "Courier",
      sortValue: (r) => r.courier,
      render: (r) => r.courier,
    },
    {
      key: "status",
      header: "Shipment Status",
      sortValue: (r) => r.status,
      render: (r) => <StatusBadge value={r.status} />,
    },
    {
      key: "transit",
      header: "Transit Hrs",
      align: "right",
      render: (r) => (r.transit_hours ? `${Number(r.transit_hours).toFixed(1)}h` : "—"),
    },
    {
      key: "cost",
      header: "Total Cost",
      align: "right",
      render: (r) =>
        formatCurrency(Number(r.shipping_cost) + Number(r.reverse_logistics_cost)),
    },
    {
      key: "scheduled",
      header: "Scheduled",
      render: (r) => formatDateTime(r.pickup_scheduled_at),
    },
  ];

  return (
    <AppShell
      title="Return Logistics"
      subtitle="Reverse pickup scheduling, carrier transit SLA analytics, & warehouse receiving"
      actions={
        <div className="flex gap-2">
          {canLogistics && (
            <button
              type="button"
              onClick={() => void openSchedule()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800"
            >
              <Truck className="w-3.5 h-3.5" />
              Schedule Pickup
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

        {loading && <PageLoadingState label="Loading reverse logistics network..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <KpiCard
                label="Reverse Shipments"
                value={formatNumber(data.summary.total_shipments)}
                tone="blue"
              />
              <KpiCard
                label="Pickup Failures"
                value={formatNumber(data.summary.failed_pickups)}
                hint={`${formatPct(data.summary.pickup_failure_rate_pct)} failure rate`}
                tone="rose"
              />
              <KpiCard
                label="Total Logistics Spend"
                value={formatCurrency(data.summary.total_logistics_spend)}
                tone="amber"
              />
              <KpiCard
                label="Active Couriers"
                value={formatNumber(data.courier_performance.length)}
              />
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
              <ChartCard
                title="Courier Transit Time & Failure SLA"
                subtitle="Average reverse transit hours vs pickup failure rate (%)"
              >
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.courier_performance}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="courier" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar
                        dataKey="avg_transit_hours"
                        name="Avg Transit (hrs)"
                        fill="#1d4ed8"
                        radius={[3, 3, 0, 0]}
                      />
                      <Bar
                        dataKey="pickup_failure_rate_pct"
                        name="Failure Rate (%)"
                        fill="#be123c"
                        radius={[3, 3, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Warehouse Receiving & Carrier Cost"
                subtitle="Courier unit economics and regional hub receiving load"
              >
                <div className="space-y-4 text-xs">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                        <th className="py-1.5 pr-3">Courier</th>
                        <th className="py-1.5 pr-3 text-right">Shipments</th>
                        <th className="py-1.5 pr-3 text-right">Avg Cost/Pkg</th>
                        <th className="py-1.5 text-right">Received</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 tabular-nums">
                      {data.courier_performance.map((c) => (
                        <tr key={c.courier}>
                          <td className="py-1.5 pr-3 font-medium text-slate-900">{c.courier}</td>
                          <td className="py-1.5 pr-3 text-right">{c.shipments}</td>
                          <td className="py-1.5 pr-3 text-right">
                            {formatCurrency(c.avg_cost_per_shipment)}
                          </td>
                          <td className="py-1.5 text-right">{c.received}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>

                  {data.warehouse_receiving.length > 0 && (
                    <div className="pt-2 border-t border-slate-200 flex flex-wrap gap-2">
                      {data.warehouse_receiving.map((w) => (
                        <span
                          key={w.warehouse}
                          className="px-2.5 py-1 rounded bg-slate-100 text-slate-800"
                        >
                          {w.warehouse}: <strong>{w.shipments}</strong> pkgs
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </ChartCard>
            </div>

            <DataTable
              rows={data.shipments}
              columns={shipCols}
              keyExtractor={(r) => r.id}
              onRowClick={(r) => setSelected(r)}
              searchFilter={(r, q) =>
                r.tracking_number.toLowerCase().includes(q) ||
                r.courier.toLowerCase().includes(q) ||
                r.status.toLowerCase().includes(q)
              }
              searchPlaceholder="Search tracking #, courier, or status..."
            />
          </>
        )}
      </div>

      {/* Shipment Detail Drawer */}
      <DetailDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.tracking_number ?? "Shipment"}
        subtitle={selected ? `Courier: ${selected.courier}` : undefined}
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 grid grid-cols-2 gap-3">
              <div>
                <p className="text-slate-500">Status</p>
                <div className="mt-1">
                  <StatusBadge value={selected.status} />
                </div>
              </div>
              <div>
                <p className="text-slate-500">Reverse Cost</p>
                <p className="font-semibold text-slate-900 mt-1 tabular-nums">
                  {formatCurrency(
                    Number(selected.shipping_cost) + Number(selected.reverse_logistics_cost)
                  )}
                </p>
              </div>
            </div>

            {selected.failure_reason && (
              <p className="text-rose-700 bg-rose-50 border border-rose-200 rounded p-2.5">
                Pickup failure note: {selected.failure_reason}
              </p>
            )}

            {canLogistics && (
              <div className="space-y-2.5 border border-slate-200 rounded-lg p-3">
                <label htmlFor="fail-rsn" className="block font-semibold text-slate-900">
                  Update Reverse Milestone
                </label>
                <input
                  id="fail-rsn"
                  type="text"
                  value={failReason}
                  onChange={(e) => setFailReason(e.target.value)}
                  placeholder="Optional failure reason (if failed)..."
                  className="w-full h-8 px-2.5 border border-slate-200 rounded"
                />
                <div className="flex flex-wrap gap-2">
                  {(["in_transit", "received", "pickup_failed"] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => void handleStatusChange(st)}
                      className="px-2.5 py-1.5 rounded bg-slate-900 hover:bg-blue-700 text-white font-medium"
                    >
                      Mark {st}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </DetailDrawer>

      {/* Schedule Pickup Drawer */}
      <DetailDrawer
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        title="Schedule Reverse Pickup"
        subtitle="Dispatch courier collection to assigned receiving hub"
      >
        <form onSubmit={handleSchedule} className="space-y-3.5 text-xs">
          <div>
            <label htmlFor="lg-rma" className="block font-medium text-slate-700 mb-1">
              Return Request
            </label>
            <select
              id="lg-rma"
              value={returnId}
              onChange={(e) => setReturnId(e.target.value)}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
              required
            >
              {rmas.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.return_number} ({r.status})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="lg-wh" className="block font-medium text-slate-700 mb-1">
              Receiving Warehouse
            </label>
            <select
              id="lg-wh"
              value={warehouseId}
              onChange={(e) => setWarehouseId(e.target.value)}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
            >
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} ({w.region})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="lg-cour" className="block font-medium text-slate-700 mb-1">
              Courier
            </label>
            <select
              id="lg-cour"
              value={courier}
              onChange={(e) => setCourier(e.target.value)}
              className="w-full h-9 px-2.5 border border-slate-300 rounded bg-white"
            >
              <option value="FastShip">FastShip</option>
              <option value="PrimeAir">PrimeAir</option>
              <option value="EcoFreight">EcoFreight</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="lg-sc" className="block font-medium text-slate-700 mb-1">
                Shipping ($)
              </label>
              <input
                id="lg-sc"
                type="number"
                step="0.01"
                value={shippingCost}
                onChange={(e) => setShippingCost(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded"
              />
            </div>
            <div>
              <label htmlFor="lg-rc" className="block font-medium text-slate-700 mb-1">
                Reverse Handling ($)
              </label>
              <input
                id="lg-rc"
                type="number"
                step="0.01"
                value={reverseCost}
                onChange={(e) => setReverseCost(e.target.value)}
                className="w-full h-9 px-2.5 border border-slate-300 rounded"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={submitting || !returnId}
            className="w-full h-9 rounded bg-blue-700 hover:bg-blue-800 text-white font-medium disabled:opacity-50"
          >
            {submitting ? "Dispatching..." : "Create Reverse Shipment"}
          </button>
        </form>
      </DetailDrawer>
    </AppShell>
  );
}
