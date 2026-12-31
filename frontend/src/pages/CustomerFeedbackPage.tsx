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
import { MessageSquarePlus, Sparkles } from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { AppShell } from "../components/layout/AppShell";
import { ChartCard } from "../components/ui/ChartCard";
import { DataTable } from "../components/ui/DataTable";
import type { ColumnDef } from "../components/ui/DataTable";
import { PageErrorState, PageLoadingState } from "../components/ui/FeedbackStates";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useAsyncData } from "../hooks/useAsyncData";
import type { FeedbackAnalyticsResponse } from "../types/api";
import { formatDateTime, formatNumber, formatPct, humanizeCode } from "../utils/format";

export function CustomerFeedbackPage() {
  const { hasPermission } = useAuth();
  const canMl = hasPermission("ml:run");

  const [sentimentFilter, setSentimentFilter] = useState("");
  const [complaintFilter, setComplaintFilter] = useState("");
  const [tab, setTab] = useState<"feedback" | "dissatisfaction" | "reviews">("feedback");
  const [banner, setBanner] = useState<string | null>(null);

  // Interactive NLP analyzer state
  const [probeText, setProbeText] = useState("");
  const [probeResult, setProbeResult] = useState<{
    sentiment_label: string;
    sentiment_score: number;
    complaint_category: string;
    keywords: string[];
  } | null>(null);
  const [probing, setProbing] = useState(false);

  const { data, loading, error, reload } = useAsyncData(
    () =>
      apiClient.feedback.get({
        sentiment_label: sentimentFilter || undefined,
        complaint_category: complaintFilter || undefined,
      }),
    [sentimentFilter, complaintFilter]
  );

  const handleReclassify = async () => {
    try {
      const res = await apiClient.feedback.reclassify();
      setBanner(
        `NLP model rescored ${String(res.feedback_reclassified ?? 0)} feedback entries & ${String(
          res.reviews_reclassified ?? 0
        )} reviews.`
      );
      reload();
    } catch (err: unknown) {
      setBanner(err instanceof ApiError ? err.message : "Reclassification failed");
    }
  };

  const handleAnalyze = async (e: FormEvent) => {
    e.preventDefault();
    if (probeText.trim().length < 3) return;
    setProbing(true);
    try {
      const res = await apiClient.feedback.score(probeText);
      setProbeResult(res);
    } finally {
      setProbing(false);
    }
  };

  type FbItem = FeedbackAnalyticsResponse["feedback_items"][number];
  const fbCols: ColumnDef<FbItem>[] = [
    {
      key: "sku",
      header: "SKU / Product",
      render: (r) => (
        <div>
          <p className="font-mono font-medium text-slate-900">{r.sku}</p>
          <p className="text-[11px] text-slate-500">{r.product_name}</p>
        </div>
      ),
    },
    {
      key: "text",
      header: "Customer Comment",
      render: (r) => <p className="max-w-md text-slate-800">{r.feedback_text}</p>,
    },
    {
      key: "sentiment",
      header: "Sentiment",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <StatusBadge value={r.sentiment_label} />
          <span className="text-[11px] text-slate-500 tabular-nums">{r.sentiment_score}</span>
        </div>
      ),
    },
    {
      key: "complaint",
      header: "Theme",
      render: (r) => humanizeCode(r.complaint_category),
    },
    {
      key: "date",
      header: "Submitted",
      render: (r) => formatDateTime(r.created_at),
    },
  ];

  type DissatRow = FeedbackAnalyticsResponse["product_dissatisfaction"][number];
  const dissatCols: ColumnDef<DissatRow>[] = [
    {
      key: "sku",
      header: "SKU / Product",
      render: (r) => (
        <div>
          <p className="font-mono font-medium text-slate-900">{r.sku}</p>
          <p className="text-[11px] text-slate-500">{r.product_name}</p>
        </div>
      ),
    },
    {
      key: "neg_pct",
      header: "Negative %",
      align: "right",
      sortValue: (r) => r.negative_share_pct,
      render: (r) => (
        <span className="font-semibold text-rose-700">{formatPct(r.negative_share_pct)}</span>
      ),
    },
    {
      key: "neg_cnt",
      header: "Neg / Total",
      align: "right",
      render: (r) => `${r.negative_count} / ${r.feedback_count}`,
    },
    {
      key: "rating",
      header: "Avg Rating",
      align: "right",
      render: (r) => (r.avg_review_rating ? `${r.avg_review_rating.toFixed(1)} / 5` : "—"),
    },
    {
      key: "theme",
      header: "Dominant Complaint",
      render: (r) => humanizeCode(r.top_complaint_theme),
    },
  ];

  return (
    <AppShell
      title="Customer Feedback"
      subtitle="Locally executed TF-IDF + domain lexicon NLP sentiment & complaint insights"
      actions={
        canMl ? (
          <button
            type="button"
            onClick={() => void handleReclassify()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Re-Score NLP Corpus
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

        {/* Interactive Offline NLP Scorer */}
        <ChartCard
          title="Interactive Feedback Sentiment Tester"
          subtitle="Run local TF-IDF + negation-aware lexicon classification on custom customer text"
        >
          <form onSubmit={handleAnalyze} className="flex flex-col sm:flex-row gap-2.5 text-xs">
            <input
              type="text"
              value={probeText}
              onChange={(e) => setProbeText(e.target.value)}
              placeholder="Paste sample review or return note (e.g., Outer carton crushed and item shattered)..."
              className="flex-1 h-9 px-3 border border-slate-300 rounded-md"
              required
            />
            <button
              type="submit"
              disabled={probing}
              className="h-9 px-4 rounded-md bg-slate-900 hover:bg-blue-700 text-white font-medium inline-flex items-center gap-1.5 shrink-0"
            >
              <MessageSquarePlus className="w-3.5 h-3.5" />
              {probing ? "Classifying..." : "Analyze Sentiment"}
            </button>
          </form>
          {probeResult && (
            <div className="mt-3 pt-3 border-t border-slate-100 flex flex-wrap items-center gap-3 text-xs">
              <StatusBadge value={probeResult.sentiment_label} />
              <span className="font-semibold tabular-nums">
                Score: {probeResult.sentiment_score.toFixed(3)}
              </span>
              <span className="text-slate-600">
                Theme: <strong>{humanizeCode(probeResult.complaint_category)}</strong>
              </span>
              <span className="text-slate-500">
                Keywords: {probeResult.keywords.join(", ") || "none"}
              </span>
            </div>
          )}
        </ChartCard>

        {loading && <PageLoadingState label="Loading sentiment & complaint analytics..." />}
        {error && <PageErrorState message={error} onRetry={reload} />}

        {data && !loading && !error && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
              <KpiCard
                label="Feedback Records"
                value={formatNumber(data.summary.total_feedback)}
                tone="blue"
              />
              <KpiCard
                label="Verified Reviews"
                value={formatNumber(data.summary.total_reviews)}
              />
              <KpiCard
                label="Negative Feedback Rate"
                value={formatPct(data.summary.negative_feedback_pct)}
                tone="rose"
              />
              <KpiCard
                label="Mean Sentiment Score"
                value={data.summary.avg_sentiment_score.toFixed(2)}
                hint="Range -1.0 to +1.0"
                tone="amber"
              />
              <KpiCard
                label="Avg Review Rating"
                value={`${data.summary.avg_review_rating.toFixed(2)} / 5`}
                tone="emerald"
              />
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
              <ChartCard
                title="Monthly Dissatisfaction Trend"
                subtitle="Sentiment distribution across monthly feedback cohorts"
              >
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.monthly_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="negative" name="Negative" stackId="a" fill="#be123c" />
                      <Bar dataKey="neutral" name="Neutral" stackId="a" fill="#94a3b8" />
                      <Bar dataKey="positive" name="Positive" stackId="a" fill="#0d9488" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Complaint Categorization"
                subtitle="Frequency of automated NLP complaint themes"
              >
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.complaint_breakdown}
                      layout="vertical"
                      margin={{ left: 30 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis type="number" tick={{ fontSize: 11 }} />
                      <YAxis
                        type="category"
                        dataKey="complaint_category"
                        width={135}
                        tick={{ fontSize: 11 }}
                      />
                      <Tooltip />
                      <Bar dataKey="count" name="Mentions" fill="#1d4ed8" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setTab("feedback")}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    tab === "feedback"
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  Feedback Stream ({data.feedback_items.length})
                </button>
                <button
                  type="button"
                  onClick={() => setTab("dissatisfaction")}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    tab === "dissatisfaction"
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  Product Dissatisfaction ({data.product_dissatisfaction.length})
                </button>
                <button
                  type="button"
                  onClick={() => setTab("reviews")}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border ${
                    tab === "reviews"
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  Product Reviews ({data.review_items.length})
                </button>
              </div>

              <div className="flex gap-2 text-xs">
                <select
                  aria-label="Sentiment Filter"
                  value={sentimentFilter}
                  onChange={(e) => setSentimentFilter(e.target.value)}
                  className="h-8 px-2.5 border border-slate-200 rounded bg-white"
                >
                  <option value="">All Sentiments</option>
                  <option value="negative">Negative</option>
                  <option value="neutral">Neutral</option>
                  <option value="positive">Positive</option>
                </select>
                <select
                  aria-label="Theme Filter"
                  value={complaintFilter}
                  onChange={(e) => setComplaintFilter(e.target.value)}
                  className="h-8 px-2.5 border border-slate-200 rounded bg-white"
                >
                  <option value="">All Themes</option>
                  {data.complaint_breakdown.map((c) => (
                    <option key={c.complaint_category} value={c.complaint_category}>
                      {humanizeCode(c.complaint_category)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {tab === "feedback" && (
              <DataTable
                rows={data.feedback_items}
                columns={fbCols}
                keyExtractor={(r) => r.id}
                searchFilter={(r, q) =>
                  r.feedback_text.toLowerCase().includes(q) || r.sku.toLowerCase().includes(q)
                }
                searchPlaceholder="Search feedback text or SKU..."
              />
            )}

            {tab === "dissatisfaction" && (
              <DataTable
                rows={data.product_dissatisfaction}
                columns={dissatCols}
                keyExtractor={(r) => r.product_id}
              />
            )}

            {tab === "reviews" && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {data.review_items.map((rev) => (
                  <div
                    key={rev.id}
                    className="bg-white border border-slate-200 rounded-lg p-3.5 text-xs shadow-sm"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-mono font-medium text-slate-900">
                        {rev.sku} · {rev.rating}/5 ★
                      </span>
                      <StatusBadge value={rev.sentiment_label} />
                    </div>
                    <p className="font-medium text-slate-800">{rev.product_name}</p>
                    <p className="text-slate-600 mt-1">{rev.review_text}</p>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
