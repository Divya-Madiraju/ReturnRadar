import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  KeyRound,
  Lock,
  RefreshCw,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { formatDateTime, humanizeCode } from "../utils/format";

interface HealthPayload {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export function SettingsPage() {
  const { user, refreshUser } = useAuth();

  const [health, setHealth] = useState<HealthPayload | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  // Password rotation state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordBanner, setPasswordBanner] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);

  const loadHealth = async () => {
    setHealthError(null);
    try {
      const resp = await fetch("/health");
      if (!resp.ok) {
        throw new Error(`Health check returned HTTP ${resp.status}`);
      }
      const data = (await resp.json()) as HealthPayload;
      setHealth(data);
    } catch (err) {
      setHealthError(err instanceof Error ? err.message : "Failed to reach health endpoint");
    }
  };

  useEffect(() => {
    void loadHealth();
  }, []);

  const handleRefreshSession = async () => {
    setRefreshing(true);
    try {
      await Promise.all([refreshUser(), loadHealth()]);
    } finally {
      setRefreshing(false);
    }
  };

  const handlePasswordChange = async (e: FormEvent) => {
    e.preventDefault();
    setPasswordBanner(null);

    if (newPassword.length < 8) {
      setPasswordBanner({
        type: "error",
        text: "New password must be at least 8 characters long.",
      });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordBanner({
        type: "error",
        text: "New password and confirmation do not match.",
      });
      return;
    }

    setChangingPassword(true);
    try {
      const res = await apiClient.auth.changePassword(currentPassword, newPassword);
      setPasswordBanner({ type: "success", text: res.message || "Password updated successfully." });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setPasswordBanner({
        type: "error",
        text: err instanceof ApiError ? err.message : "Unable to update password.",
      });
    } finally {
      setChangingPassword(false);
    }
  };

  return (
    <AppShell
      title="Platform Settings & Security"
      subtitle="Authenticated session preferences, credential rotation, and runtime governance"
      showFilterBar={false}
      actions={
        <button
          type="button"
          disabled={refreshing}
          onClick={() => void handleRefreshSession()}
          className="h-8 px-3 border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-medium rounded inline-flex items-center gap-1.5 disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
          Refresh Session & Health
        </button>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center">
                <UserCheck className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Authenticated Identity</h2>
                <p className="text-xs text-slate-500">
                  Active profile and granted RBAC permissions
                </p>
              </div>
            </div>
            <StatusBadge
              value={user?.is_active ? "active" : "inactive"}
              label={user?.is_active ? "Active Session" : "Inactive"}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="border border-slate-200 rounded p-3">
              <p className="text-slate-500">Full Name</p>
              <p className="font-semibold text-slate-900 mt-0.5">{user?.full_name ?? "—"}</p>
            </div>
            <div className="border border-slate-200 rounded p-3">
              <p className="text-slate-500">Email Address</p>
              <p className="font-medium text-slate-900 mt-0.5">{user?.email ?? "—"}</p>
            </div>
            <div className="border border-slate-200 rounded p-3">
              <p className="text-slate-500">Assigned Role</p>
              <p className="font-semibold text-slate-900 mt-0.5">
                {user ? humanizeCode(user.role) : "—"}
              </p>
            </div>
            <div className="border border-slate-200 rounded p-3">
              <p className="text-slate-500">Last Login</p>
              <p className="font-medium text-slate-900 mt-0.5">
                {formatDateTime(user?.last_login_at)}
              </p>
            </div>
          </div>

          <div>
            <p className="text-xs font-medium text-slate-700 mb-2">
              Effective Permission Grants ({user?.permissions.length ?? 0})
            </p>
            <div className="flex flex-wrap gap-1.5">
              {(user?.permissions ?? []).map((perm) => (
                <span
                  key={perm}
                  className="px-2 py-0.5 text-[11px] font-mono bg-slate-100 text-slate-700 border border-slate-200 rounded"
                >
                  {perm}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-slate-100 text-slate-700 flex items-center justify-center">
              <KeyRound className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Credential & Password Rotation</h2>
              <p className="text-xs text-slate-500">
                Secured via Argon2id password hashing and audit-logged on change
              </p>
            </div>
          </div>

          {passwordBanner && (
            <div
              className={`px-3.5 py-2.5 rounded border text-xs flex items-center gap-2 ${
                passwordBanner.type === "success"
                  ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                  : "bg-rose-50 border-rose-200 text-rose-800"
              }`}
            >
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{passwordBanner.text}</span>
            </div>
          )}

          <form onSubmit={handlePasswordChange} className="space-y-3 text-xs">
            <div>
              <label
                htmlFor="current-password"
                className="block font-medium text-slate-700 mb-1"
              >
                Current Password
              </label>
              <input
                id="current-password"
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full h-9 px-3 border border-slate-200 rounded focus:outline-none focus:ring-1 focus:ring-blue-600"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label htmlFor="new-password" className="block font-medium text-slate-700 mb-1">
                  New Password
                </label>
                <input
                  id="new-password"
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full h-9 px-3 border border-slate-200 rounded focus:outline-none focus:ring-1 focus:ring-blue-600"
                />
              </div>
              <div>
                <label
                  htmlFor="confirm-password"
                  className="block font-medium text-slate-700 mb-1"
                >
                  Confirm New Password
                </label>
                <input
                  id="confirm-password"
                  type="password"
                  required
                  minLength={8}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat new password"
                  className="w-full h-9 px-3 border border-slate-200 rounded focus:outline-none focus:ring-1 focus:ring-blue-600"
                />
              </div>
            </div>

            <div className="pt-1 flex justify-end">
              <button
                type="submit"
                disabled={changingPassword}
                className="h-9 px-4 bg-slate-900 hover:bg-slate-800 text-white font-medium rounded inline-flex items-center gap-1.5 disabled:opacity-50"
              >
                <Lock className="w-3.5 h-3.5" />
                {changingPassword ? "Updating..." : "Update Password"}
              </button>
            </div>
          </form>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center">
                <Activity className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Backend Service Telemetry</h2>
                <p className="text-xs text-slate-500">Live response from /health probe</p>
              </div>
            </div>
            <StatusBadge
              value={health?.status === "healthy" ? "healthy" : "warning"}
              label={health?.status ?? (healthError ? "unreachable" : "checking")}
            />
          </div>

          {healthError ? (
            <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded p-3">
              {healthError}
            </p>
          ) : (
            <div className="grid grid-cols-3 gap-3 text-xs">
              <div className="border border-slate-200 rounded p-3">
                <p className="text-slate-500">Service</p>
                <p className="font-semibold text-slate-900 mt-0.5">
                  {health?.service ?? "ReturnRadar"}
                </p>
              </div>
              <div className="border border-slate-200 rounded p-3">
                <p className="text-slate-500">API Version</p>
                <p className="font-mono font-semibold text-slate-900 mt-0.5">
                  {health?.version ?? "—"}
                </p>
              </div>
              <div className="border border-slate-200 rounded p-3">
                <p className="text-slate-500">Environment</p>
                <p className="font-medium text-slate-900 mt-0.5 capitalize">
                  {health?.environment ?? "—"}
                </p>
              </div>
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-slate-100 text-slate-700 flex items-center justify-center">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Governance & Compliance Guardrails
              </h2>
              <p className="text-xs text-slate-500">
                Active platform safeguards for customer fairness, financial accuracy, and auditability
              </p>
            </div>
          </div>

          <ul className="space-y-2 text-xs text-slate-700">
            <li className="flex items-start gap-2">
              <Database className="w-3.5 h-3.5 text-blue-600 mt-0.5 shrink-0" />
              <span>
                <strong>Synthetic Test Data Labeling:</strong> Generated evaluation records are
                tagged with <code className="font-mono text-slate-900">is_synthetic=true</code>{" "}
                to prevent mixing synthetic scenarios with production transactions.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 mt-0.5 shrink-0" />
              <span>
                <strong>Non-Punitive Risk Intelligence:</strong> ML anomaly and fraud-risk
                signals remain strictly advisory for authorized human investigation; no customer is
                auto-blocked or penalized.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 text-slate-600 mt-0.5 shrink-0" />
              <span>
                <strong>Financial & RBAC Segregation:</strong> Refund disbursements, recoverable
                inventory offsets, reverse logistics costs, and PII require explicit RBAC permission
                grants.
              </span>
            </li>
          </ul>
        </div>
      </div>
    </AppShell>
  );
}
