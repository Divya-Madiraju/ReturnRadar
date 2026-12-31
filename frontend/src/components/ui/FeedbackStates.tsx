import { AlertCircle, Inbox, Loader2, RefreshCw } from "lucide-react";

export function PageLoadingState({ label = "Loading live telemetry..." }: { label?: string }) {
  return (
    <div className="bg-white border border-slate-200 rounded-lg p-12 flex flex-col items-center justify-center text-slate-500">
      <Loader2 className="w-6 h-6 animate-spin text-blue-600 mb-2" />
      <p className="text-xs font-medium">{label}</p>
    </div>
  );
}

export function PageErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="bg-rose-50 border border-rose-200 rounded-lg p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold text-rose-900">Unable to load view data</p>
          <p className="text-xs text-rose-700 mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded bg-white border border-rose-200 text-rose-800 hover:bg-rose-100 shrink-0"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="bg-white border border-slate-200 rounded-lg p-10 text-center">
      <Inbox className="w-7 h-7 text-slate-400 mx-auto mb-2" />
      <p className="text-sm font-semibold text-slate-800">{title}</p>
      <p className="text-xs text-slate-500 mt-1">{description}</p>
    </div>
  );
}
