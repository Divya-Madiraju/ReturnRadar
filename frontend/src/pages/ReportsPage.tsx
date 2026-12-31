import { useState } from "react";
import { Download, FileBarChart2, Image as ImageIcon } from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { useAuth } from "../context/AuthContext";
import { useGlobalFilters } from "../context/FilterContext";
import { useAsyncData } from "../hooks/useAsyncData";
import { humanizeCode } from "../utils/format";

const REPORT_TEMPLATES = [
  {
    id: "executive_summary",
    title: "Executive Summary",
    desc: "Portfolio KPIs, top return reasons, highest-return SKUs, and active recommendations",
  },
  {
    id: "financial_impact",
    title: "Financial & Net Impact",
    desc: "Gross returned value, refund expenditure, recovery offsets, logistics, & margin impact",
  },
  {
    id: "supplier_quality",
    title: "Supplier & Batch Quality",
    desc: "Vendor scorecards, confirmed QC defects, and high-risk production batches",
  },
  {
    id: "ml_risk_intelligence",
    title: "ML & Anomaly Intelligence",
    desc: "4-model classifier validation, high-risk SKUs, and open anomaly detections",
  },
] as const;

const ML_CHARTS = [
  { key: "model_comparison", label: "Model Comparison Bar" },
  { key: "roc_and_calibration", label: "ROC & Calibration Curves" },
  { key: "feature_importance", label: "Feature Importance Drivers" },
  { key: "forecast_residuals", label: "Forecast & Residual Distribution" },
] as const;

function triggerBlobDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export function ReportsPage() {
  const { hasPermission } = useAuth();
  const { filters } = useGlobalFilters();
  const canExport = hasPermission("reports:export");
  const filterKey = JSON.stringify(filters);

  const [reportType, setReportType] = useState<string>("executive_summary");
  const [exporting, setExporting] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    () => apiClient.reports.preview(reportType, filters),
    [reportType, filterKey]
  );

  const handleExport = async (format: "csv" | "xlsx" | "pdf") => {
    setExporting(format);
    setBanner(null);
    try {
      const blob = await apiClient.reports.exportFile(reportType, format, filters);
      const filename = `returnradar_${reportType}.${format}`;
      triggerBlobDownload(blob, filename);
      setBanner(`Downloaded ${filename} (${blob.size} bytes).`);
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : `Failed to export ${format.toUpperCase()}`);
    } finally {
      setExporting(null);
    }
  };

  const handleChartDownload = async (chartKey: string) => {
    setBanner(null);
    try {
      const blob = await apiClient.ml.chartBlob(chartKey);
      triggerBlobDownload(blob, `returnradar_${chartKey}.png`);
      setBanner(`Exported diagnostic PNG: returnradar_${chartKey}.png`);
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Failed to download chart PNG");
    }
  };

  return (
    <AppShell
      title="Reports"
      subtitle="Live database-backed CSV, Excel (.xlsx), PDF reports, and Matplotlib ML artifacts"
      showFilterBar
      actions={
        canExport ? (
          <div className="flex flex-wrap gap-1.5">
            {(["csv", "xlsx", "pdf"] as const).map((fmt) => (
              <button
                key={fmt}
                type="button"
                disabled={exporting !== null}
                onClick={() => void handleExport(fmt)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-slate-900 text-white hover:bg-blue-700 disabled:opacity-50 uppercase"
              >
                <Download className="w-3.5 h-3.5" />
                {exporting === fmt ? `Exporting ${fmt}...` : `Export ${fmt}`}
              </button>
            ))}
          </div>
        ) : undefined
      }
    >
      <div className="space-y-5">
        {banner && (
          <div className="text-xs font-medium text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-4 py-2.5">
            {banner}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {REPORT_TEMPLATES.map((tpl) => {
            const active = reportType === tpl.id;
            return (
              <button
                key={tpl.id}
                type="button"
                onClick={() => setReportType(tpl.id)}
                className={`text-left p-3.5 rounded-lg border transition-colors ${
                  active
                    ? "bg-blue-50 border-blue-600 ring-1 ring-blue-600"
                    : "bg-white border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center gap-2 text-xs font-semibold text-slate-900">
                  <FileBarChart2 className="w-4 h-4 text-blue-700" />
                  <span>{tpl.title}</span>
                </div>
                <p className="text-[11px] text-slate-600 mt-1">{tpl.desc}</p>
              </button>
            );
          })}
        </div>

        {loading && <PageLoadingState label="Assembling live report preview..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <div className="space-y-5">
            <ChartCard title={data.title} subtitle={`Generated at ${data.generated_at}`}>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 text-xs">
                {Object.entries(data.kpis).map(([key, val]) => (
                  <div key={key} className="bg-slate-50 border border-slate-200 rounded p-2.5">
                    <p className="text-[11px] text-slate-500 truncate">{humanizeCode(key)}</p>
                    <p className="text-sm font-bold text-slate-900 tabular-nums mt-0.5 truncate">
                      {String(val)}
                    </p>
                  </div>
                ))}
              </div>
            </ChartCard>

            {data.sections.map((sec) => (
              <ChartCard key={sec.name} title={sec.name}>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                        {sec.columns.map((col) => (
                          <th key={col} className="py-2 pr-4">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {sec.rows.length === 0 ? (
                        <tr>
                          <td colSpan={sec.columns.length} className="py-4 text-slate-500">
                            No rows for selected filter scope.
                          </td>
                        </tr>
                      ) : (
                        sec.rows.map((row, idx) => (
                          <tr key={idx}>
                            {row.map((cell, cIdx) => (
                              <td key={cIdx} className="py-2 pr-4 text-slate-800">
                                {String(cell)}
                              </td>
                            ))}
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </ChartCard>
            ))}

            <ChartCard
              title="Diagnostic Matplotlib ML Chart Artifacts (PNG)"
              subtitle="Download publication-grade ROC, calibration, feature importance, and residual plots"
            >
              <div className="flex flex-wrap gap-2">
                {ML_CHARTS.map((ch) => (
                  <button
                    key={ch.key}
                    type="button"
                    onClick={() => void handleChartDownload(ch.key)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded border border-slate-200 bg-white hover:bg-slate-50 text-slate-800"
                  >
                    <ImageIcon className="w-3.5 h-3.5 text-blue-700" />
                    {ch.label}
                  </button>
                ))}
              </div>
            </ChartCard>
          </div>
        )}
      </div>
    </AppShell>
  );
}
