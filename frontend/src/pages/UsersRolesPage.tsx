import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Check, KeyRound, Plus, ScrollText, Shield, UserCheck, Users } from "lucide-react";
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
import type { AuditLogItem, RoleSummary, UserProfile } from "../types/api";
import { formatDateTime, formatNumber, humanizeCode } from "../utils/format";

export function UsersRolesPage() {
  const { user: currentUser, hasPermission } = useAuth();
  const canManageUsers = hasPermission("admin:users");

  const [tab, setTab] = useState<"users" | "roles" | "audit">("users");
  const [actionFilter, setActionFilter] = useState("");
  const [banner, setBanner] = useState<string | null>(null);

  // Edit drawer
  const [selectedUser, setSelectedUser] = useState<UserProfile | null>(null);
  const [editFullName, setEditFullName] = useState("");
  const [editRoleName, setEditRoleName] = useState("");
  const [editDepartment, setEditDepartment] = useState("");
  const [editIsActive, setEditIsActive] = useState(true);
  const [savingEdit, setSavingEdit] = useState(false);

  // Create drawer
  const [createOpen, setCreateOpen] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [newFullName, setNewFullName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRoleName, setNewRoleName] = useState("analyst");
  const [newDepartment, setNewDepartment] = useState("");
  const [creating, setCreating] = useState(false);

  // Audit drawer
  const [selectedAudit, setSelectedAudit] = useState<AuditLogItem | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    async () => {
      if (!canManageUsers) {
        return {
          users: { items: [] as UserProfile[], total: 0, limit: 100, offset: 0 },
          roles: [] as RoleSummary[],
          auditLogs: { items: [] as AuditLogItem[], total: 0, limit: 100, offset: 0 },
        };
      }
      const [users, roles, auditLogs] = await Promise.all([
        apiClient.admin.users({ limit: 100, offset: 0 }),
        apiClient.admin.roles(),
        apiClient.admin.auditLogs({
          limit: 100,
          offset: 0,
          action: actionFilter.trim() || undefined,
        }),
      ]);
      return { users, roles, auditLogs };
    },
    [canManageUsers, actionFilter]
  );

  const allPermissionCodes = useMemo(() => {
    const codes = new Set<string>();
    for (const r of data?.roles ?? []) {
      for (const perm of r.permissions) {
        codes.add(perm);
      }
    }
    return Array.from(codes).sort();
  }, [data]);

  const openEditDrawer = (u: UserProfile, roles: RoleSummary[]) => {
    setSelectedUser(u);
    setEditFullName(u.full_name);
    setEditRoleName(u.role || roles[0]?.name || "analyst");
    setEditDepartment(u.department ?? "");
    setEditIsActive(u.is_active);
  };

  const openCreateDrawer = (roles: RoleSummary[]) => {
    setNewEmail("");
    setNewFullName("");
    setNewPassword("");
    setNewRoleName(roles[0]?.name ?? "analyst");
    setNewDepartment("");
    setCreateOpen(true);
  };

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedUser) return;
    setSavingEdit(true);
    setBanner(null);
    try {
      const updated = await apiClient.admin.updateUser(selectedUser.id, {
        full_name: editFullName.trim(),
        role_name: editRoleName,
        department: editDepartment.trim() || null,
        is_active: editIsActive,
      });
      setBanner(`Updated account "${updated.email}" (${humanizeCode(updated.role)}).`);
      setSelectedUser(null);
      reload();
    } catch (err) {
      setBanner(err instanceof ApiError ? err.message : "Failed to update user account.");
    } finally {
      setSavingEdit(false);
    }
  };

  const handleCreateUser = async (e: FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setBanner(null);
    try {
      const created = await apiClient.admin.createUser({
        email: newEmail.trim(),
        full_name: newFullName.trim(),
        password: newPassword,
        role_name: newRoleName,
        department: newDepartment.trim() || null,
      });
      setBanner(`Created platform user "${created.email}" with role ${humanizeCode(created.role)}.`);
      setCreateOpen(false);
      reload();
    } catch (err) {
      setBanner(err instanceof ApiError ? err.message : "Failed to create user account.");
    } finally {
      setCreating(false);
    }
  };

  if (!canManageUsers) {
    return (
      <AppShell
        title="User & Role Management"
        subtitle="Enterprise RBAC access directory, permission matrix, and immutable audit trail"
        showFilterBar={false}
      >
        <div className="bg-white border border-amber-200 rounded-lg p-6 max-w-xl">
          <div className="flex items-start gap-3">
            <Shield className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Administrator Access Required</h2>
              <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                Permission <code className="font-mono text-slate-800">admin:users</code> is
                required to view or modify user accounts, RBAC roles, and security audit logs.
              </p>
            </div>
          </div>
        </div>
      </AppShell>
    );
  }

  if (loading && !data) {
    return (
      <AppShell
        title="User & Role Management"
        subtitle="Enterprise RBAC access directory, permission matrix, and immutable audit trail"
        showFilterBar={false}
      >
        <PageLoadingState label="Loading user directory, roles, and audit logs..." />
      </AppShell>
    );
  }

  if (error || !data) {
    return (
      <AppShell title="User & Role Management" showFilterBar={false}>
        <PageErrorState message={error ?? "Unable to load admin workspace"} onRetry={reload} />
      </AppShell>
    );
  }

  const { users, roles, auditLogs } = data;
  const activeUsers = users.items.filter((u) => u.is_active).length;

  const userColumns: ColumnDef<UserProfile>[] = [
    {
      key: "full_name",
      header: "User",
      sortValue: (u) => u.full_name,
      render: (u) => (
        <div>
          <p className="font-medium text-slate-900">
            {u.full_name}
            {currentUser?.id === u.id && (
              <span className="ml-1.5 text-[10px] font-medium px-1.5 py-0.5 bg-blue-50 text-blue-700 rounded border border-blue-200">
                You
              </span>
            )}
          </p>
          <p className="text-[11px] text-slate-500">{u.email}</p>
        </div>
      ),
    },
    {
      key: "role",
      header: "RBAC Role",
      sortValue: (u) => u.role,
      render: (u) => <span className="text-xs font-medium text-slate-800">{humanizeCode(u.role)}</span>,
    },
    {
      key: "department",
      header: "Department",
      sortValue: (u) => u.department ?? "",
      render: (u) => <span className="text-xs text-slate-600">{u.department || "—"}</span>,
    },
    {
      key: "permissions",
      header: "Grants",
      align: "right",
      sortValue: (u) => u.permissions.length,
      render: (u) => <span className="tabular-nums text-xs">{u.permissions.length}</span>,
    },
    {
      key: "is_active",
      header: "Status",
      sortValue: (u) => (u.is_active ? 1 : 0),
      render: (u) => (
        <StatusBadge value={u.is_active ? "active" : "inactive"} label={u.is_active ? "Active" : "Inactive"} />
      ),
    },
    {
      key: "last_login_at",
      header: "Last Login",
      sortValue: (u) => u.last_login_at ?? "",
      render: (u) => <span className="text-xs text-slate-600">{formatDateTime(u.last_login_at)}</span>,
    },
    {
      key: "actions",
      header: "Manage",
      align: "right",
      render: (u) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            openEditDrawer(u, roles);
          }}
          className="text-xs text-blue-700 hover:text-blue-900 font-medium"
        >
          Edit
        </button>
      ),
    },
  ];

  const auditColumns: ColumnDef<AuditLogItem>[] = [
    {
      key: "action",
      header: "Action",
      sortValue: (a) => a.action,
      render: (a) => <span className="font-mono text-xs font-medium text-slate-900">{a.action}</span>,
    },
    {
      key: "entity_type",
      header: "Entity",
      sortValue: (a) => a.entity_type,
      render: (a) => (
        <span className="text-xs text-slate-700">
          {humanizeCode(a.entity_type)}
          {a.entity_id ? ` · ${a.entity_id.slice(0, 12)}` : ""}
        </span>
      ),
    },
    {
      key: "actor_user_id",
      header: "Actor ID",
      render: (a) => (
        <span className="font-mono text-[11px] text-slate-600">
          {a.actor_user_id ? a.actor_user_id.slice(0, 8) : "system"}
        </span>
      ),
    },
    {
      key: "ip_address",
      header: "IP Address",
      render: (a) => <span className="font-mono text-[11px] text-slate-500">{a.ip_address ?? "—"}</span>,
    },
    {
      key: "created_at",
      header: "Timestamp",
      sortValue: (a) => a.created_at,
      render: (a) => <span className="text-xs text-slate-600">{formatDateTime(a.created_at)}</span>,
    },
  ];

  return (
    <AppShell
      title="User & Role Management"
      subtitle="Enterprise RBAC access directory, permission matrix, and immutable audit trail"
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
            label="Platform Accounts"
            value={formatNumber(users.total)}
            tone="blue"
            icon={<Users className="w-4 h-4" />}
          />
          <KpiCard
            label="Active Users (Loaded)"
            value={formatNumber(activeUsers)}
            tone="emerald"
            icon={<UserCheck className="w-4 h-4" />}
          />
          <KpiCard
            label="Configured RBAC Roles"
            value={formatNumber(roles.length)}
            tone="amber"
            hint={`${allPermissionCodes.length} unique permissions`}
            icon={<KeyRound className="w-4 h-4" />}
          />
          <KpiCard
            label="Audit Trail Events"
            value={formatNumber(auditLogs.total)}
            tone="default"
            icon={<ScrollText className="w-4 h-4" />}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex bg-white border border-slate-200 rounded-lg p-0.5">
            <button
              type="button"
              onClick={() => setTab("users")}
              className={`px-3 py-1.5 text-xs font-medium rounded-md ${
                tab === "users" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              User Directory ({users.total})
            </button>
            <button
              type="button"
              onClick={() => setTab("roles")}
              className={`px-3 py-1.5 text-xs font-medium rounded-md ${
                tab === "roles" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              RBAC Role Matrix ({roles.length})
            </button>
            <button
              type="button"
              onClick={() => setTab("audit")}
              className={`px-3 py-1.5 text-xs font-medium rounded-md ${
                tab === "audit" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Audit Logs ({auditLogs.total})
            </button>
          </div>

          <button
            type="button"
            onClick={() => openCreateDrawer(roles)}
            className="h-8 px-3 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded inline-flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            Create User
          </button>
        </div>

        {tab === "users" && (
          <DataTable
            rows={users.items}
            columns={userColumns}
            keyExtractor={(u) => u.id}
            onRowClick={(u) => openEditDrawer(u, roles)}
            searchPlaceholder="Search by name, email, role, or department..."
            searchFilter={(u, q) =>
              u.full_name.toLowerCase().includes(q) ||
              u.email.toLowerCase().includes(q) ||
              u.role.toLowerCase().includes(q) ||
              (u.department ?? "").toLowerCase().includes(q)
            }
            emptyMessage="No user accounts found."
          />
        )}

        {tab === "roles" && (
          <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-900">
                Role-Based Access Control (RBAC) Matrix
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Granular permissions enforced by backend API route dependencies across financial,
                analytics, ML, QC, and admin domains.
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200">
                    <th className="px-4 py-2.5 font-semibold text-slate-700">Permission Code</th>
                    {roles.map((r) => (
                      <th
                        key={r.id}
                        className="px-3 py-2.5 font-semibold text-slate-700 text-center whitespace-nowrap"
                      >
                        <div>{humanizeCode(r.name)}</div>
                        <div className="text-[10px] font-normal text-slate-500">
                          {r.permissions.length} grants
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {allPermissionCodes.map((perm) => (
                    <tr key={perm} className="hover:bg-slate-50/70">
                      <td className="px-4 py-2 font-mono text-[11px] text-slate-800">{perm}</td>
                      {roles.map((r) => {
                        const granted = r.permissions.includes(perm);
                        return (
                          <td key={`${r.id}-${perm}`} className="px-3 py-2 text-center">
                            {granted ? (
                              <span
                                aria-label={`${r.name} has ${perm}`}
                                className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200"
                              >
                                <Check className="w-3 h-3" />
                              </span>
                            ) : (
                              <span className="text-slate-300">—</span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "audit" && (
          <div className="space-y-3">
            <div className="bg-white border border-slate-200 rounded-lg p-3 flex items-center gap-3">
              <input
                type="search"
                value={actionFilter}
                onChange={(e) => setActionFilter(e.target.value)}
                placeholder="Filter audit logs by action prefix (e.g. admin., auth., returns.)..."
                className="h-8 px-3 text-xs border border-slate-200 rounded w-full max-w-md focus:outline-none focus:ring-1 focus:ring-blue-600"
              />
            </div>

            <DataTable
              rows={auditLogs.items}
              columns={auditColumns}
              keyExtractor={(a) => a.id}
              onRowClick={(a) => setSelectedAudit(a)}
              searchPlaceholder="Filter loaded audit events..."
              searchFilter={(a, q) =>
                a.action.toLowerCase().includes(q) ||
                a.entity_type.toLowerCase().includes(q) ||
                (a.entity_id ?? "").toLowerCase().includes(q)
              }
              emptyMessage="No audit log events recorded."
            />
          </div>
        )}
      </div>

      <DetailDrawer
        open={Boolean(selectedUser)}
        onClose={() => setSelectedUser(null)}
        title={selectedUser ? `Edit User · ${selectedUser.full_name}` : ""}
        subtitle={selectedUser?.email}
      >
        {selectedUser && (
          <form onSubmit={handleSaveEdit} className="space-y-4 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={editFullName}
                onChange={(e) => setEditFullName(e.target.value)}
                className="w-full h-9 px-3 border border-slate-200 rounded focus:outline-none focus:ring-1 focus:ring-blue-600"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">RBAC Role</label>
              <select
                value={editRoleName}
                onChange={(e) => setEditRoleName(e.target.value)}
                className="w-full h-9 px-3 border border-slate-200 rounded bg-white"
              >
                {roles.map((r) => (
                  <option key={r.id} value={r.name}>
                    {humanizeCode(r.name)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Department</label>
              <input
                type="text"
                value={editDepartment}
                onChange={(e) => setEditDepartment(e.target.value)}
                placeholder="e.g. Reverse Logistics, Risk Ops"
                className="w-full h-9 px-3 border border-slate-200 rounded"
              />
            </div>
            <label className="inline-flex items-center gap-2 text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={editIsActive}
                disabled={currentUser?.id === selectedUser.id}
                onChange={(e) => setEditIsActive(e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
              Account active
              {currentUser?.id === selectedUser.id && (
                <span className="text-[11px] text-slate-400">(Cannot deactivate own account)</span>
              )}
            </label>
            <div className="pt-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSelectedUser(null)}
                className="h-9 px-4 border border-slate-200 rounded text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={savingEdit}
                className="h-9 px-4 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded disabled:opacity-50"
              >
                {savingEdit ? "Saving..." : "Save Changes"}
              </button>
            </div>
          </form>
        )}
      </DetailDrawer>

      <DetailDrawer
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Platform User"
        subtitle="Provision an account with RBAC role and Argon2id credentials"
      >
        <form onSubmit={handleCreateUser} className="space-y-4 text-xs">
          <div>
            <label className="block font-medium text-slate-700 mb-1">Work Email</label>
            <input
              type="email"
              required
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              placeholder="operator@returnradar.io"
              className="w-full h-9 px-3 border border-slate-200 rounded"
            />
          </div>
          <div>
            <label className="block font-medium text-slate-700 mb-1">Full Name</label>
            <input
              type="text"
              required
              minLength={2}
              value={newFullName}
              onChange={(e) => setNewFullName(e.target.value)}
              placeholder="Maya Patel"
              className="w-full h-9 px-3 border border-slate-200 rounded"
            />
          </div>
          <div>
            <label className="block font-medium text-slate-700 mb-1">Initial Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full h-9 px-3 border border-slate-200 rounded"
            />
          </div>
          <div>
            <label className="block font-medium text-slate-700 mb-1">Assigned Role</label>
            <select
              value={newRoleName}
              onChange={(e) => setNewRoleName(e.target.value)}
              className="w-full h-9 px-3 border border-slate-200 rounded bg-white"
            >
              {roles.map((r) => (
                <option key={r.id} value={r.name}>
                  {humanizeCode(r.name)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-medium text-slate-700 mb-1">Department</label>
            <input
              type="text"
              value={newDepartment}
              onChange={(e) => setNewDepartment(e.target.value)}
              placeholder="e.g. Quality Assurance"
              className="w-full h-9 px-3 border border-slate-200 rounded"
            />
          </div>
          <div className="pt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="h-9 px-4 border border-slate-200 rounded text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="h-9 px-4 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded disabled:opacity-50"
            >
              {creating ? "Creating..." : "Create Account"}
            </button>
          </div>
        </form>
      </DetailDrawer>

      <DetailDrawer
        open={Boolean(selectedAudit)}
        onClose={() => setSelectedAudit(null)}
        title={selectedAudit?.action ?? ""}
        subtitle={selectedAudit ? formatDateTime(selectedAudit.created_at) : undefined}
      >
        {selectedAudit && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div className="border border-slate-200 rounded p-2.5">
                <p className="text-slate-500">Entity</p>
                <p className="font-medium text-slate-900 mt-0.5">
                  {humanizeCode(selectedAudit.entity_type)}
                </p>
              </div>
              <div className="border border-slate-200 rounded p-2.5">
                <p className="text-slate-500">IP Address</p>
                <p className="font-mono text-slate-900 mt-0.5">
                  {selectedAudit.ip_address ?? "—"}
                </p>
              </div>
            </div>
            {selectedAudit.notes && (
              <div className="bg-slate-50 border border-slate-200 rounded p-3 text-slate-800">
                {selectedAudit.notes}
              </div>
            )}
            <div>
              <p className="text-slate-500 mb-1.5 font-medium">Audit Event Details</p>
              <pre className="bg-slate-900 text-slate-100 rounded p-3 overflow-x-auto text-[11px] leading-relaxed">
                {JSON.stringify(selectedAudit.details ?? {}, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </DetailDrawer>
    </AppShell>
  );
}
