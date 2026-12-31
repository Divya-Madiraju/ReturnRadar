import type { ReactNode } from "react";

interface KpiCardProps {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "default" | "blue" | "emerald" | "amber" | "rose";
  icon?: ReactNode;
}

const TONE_ACCENT: Record<NonNullable<KpiCardProps["tone"]>, string> = {
  default: "border-t-slate-400",
  blue: "border-t-blue-600",
  emerald: "border-t-emerald-600",
  amber: "border-t-amber-500",
  rose: "border-t-rose-600",
};

export function KpiCard({ label, value, hint, tone = "default", icon }: KpiCardProps) {
  return (
    <div
      className={`bg-white border border-slate-200 border-t-2 ${TONE_ACCENT[tone]} rounded-lg px-4 py-3.5 shadow-sm`}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium text-slate-500 truncate">{label}</p>
        {icon && <span className="text-slate-400 shrink-0">{icon}</span>}
      </div>
      <p className="text-xl font-bold text-slate-900 tabular-nums mt-1 truncate" title={String(value)}>
        {value}
      </p>
      {hint && <p className="text-[11px] text-slate-500 mt-1 truncate">{hint}</p>}
    </div>
  );
}
