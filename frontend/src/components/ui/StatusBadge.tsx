const STATUS_STYLE_MAP: Record<string, string> = {
  // Positive / healthy
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  healthy: "bg-emerald-50 text-emerald-700 border-emerald-200",
  restock: "bg-emerald-50 text-emerald-700 border-emerald-200",
  implemented: "bg-emerald-50 text-emerald-700 border-emerald-200",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  positive: "bg-emerald-50 text-emerald-700 border-emerald-200",
  low: "bg-emerald-50 text-emerald-700 border-emerald-200",
  received: "bg-emerald-50 text-emerald-700 border-emerald-200",
  like_new: "bg-emerald-50 text-emerald-700 border-emerald-200",
  active: "bg-emerald-50 text-emerald-700 border-emerald-200",

  // Blue / in progress
  requested: "bg-blue-50 text-blue-700 border-blue-200",
  in_progress: "bg-blue-50 text-blue-700 border-blue-200",
  under_review: "bg-blue-50 text-blue-700 border-blue-200",
  investigating: "bg-blue-50 text-blue-700 border-blue-200",
  acknowledged: "bg-blue-50 text-blue-700 border-blue-200",
  in_transit: "bg-blue-50 text-blue-700 border-blue-200",
  pickup_scheduled: "bg-blue-50 text-blue-700 border-blue-200",
  repair: "bg-blue-50 text-blue-700 border-blue-200",

  // Amber / warning / attention
  medium: "bg-amber-50 text-amber-800 border-amber-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  elevated: "bg-amber-50 text-amber-800 border-amber-200",
  watch: "bg-amber-50 text-amber-800 border-amber-200",
  pending_review: "bg-amber-50 text-amber-800 border-amber-200",
  inspection_pending: "bg-amber-50 text-amber-800 border-amber-200",
  refund_processing: "bg-amber-50 text-amber-800 border-amber-200",
  quarantine: "bg-amber-50 text-amber-800 border-amber-200",
  open: "bg-amber-50 text-amber-800 border-amber-200",

  // Critical / high / rejected
  critical: "bg-rose-50 text-rose-700 border-rose-200",
  critical_review: "bg-rose-50 text-rose-700 border-rose-200",
  high: "bg-rose-50 text-rose-700 border-rose-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
  dispose: "bg-rose-50 text-rose-700 border-rose-200",
  negative: "bg-rose-50 text-rose-700 border-rose-200",
  pickup_failed: "bg-rose-50 text-rose-700 border-rose-200",

  // Neutral / dismissed
  dismissed: "bg-slate-100 text-slate-600 border-slate-200",
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  inactive: "bg-slate-100 text-slate-600 border-slate-200",
};

interface StatusBadgeProps {
  value: string;
  label?: string;
}

export function StatusBadge({ value, label }: StatusBadgeProps) {
  const key = value.toLowerCase().replace(/\s+/g, "_");
  const style = STATUS_STYLE_MAP[key] ?? "bg-slate-100 text-slate-700 border-slate-200";
  const display = label ?? value.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium border capitalize whitespace-nowrap ${style}`}
    >
      {display}
    </span>
  );
}
