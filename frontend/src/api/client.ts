import type {
  AnalyticsFilters,
  AnomalyListResponse,
  AuditLogItem,
  BackupSnapshotSummary,
  BackupVerificationResult,
  CustomerHistoryResponse,
  CustomerIntelligenceResponse,
  CustomerItem,
  DashboardOverviewResponse,
  DefectItem,
  FeedbackAnalyticsResponse,
  FilterOptionsResponse,
  FinancialAnalyticsResponse,
  ForecastingResponse,
  InspectionListResponse,
  LogisticsOverviewResponse,
  MLBenchmarkResponse,
  MLPredictionsResponse,
  NotificationListResponse,
  OrderItemRecord,
  PaginatedResponse,
  PolicyVersion,
  PolicyViolation,
  ProductAnalyticsResponse,
  ProductDrilldownResponse,
  ProductItem,
  ReasonAnalyticsResponse,
  RecommendationListResponse,
  RefundRecord,
  ReportPreviewResponse,
  ReturnPolicy,
  ReturnRequest,
  RiskAssessmentListResponse,
  RoleSummary,
  RootCauseResponse,
  SingleRiskPrediction,
  SupplierAnalyticsResponse,
  TokenResponse,
  TrendAnalyticsResponse,
  UserProfile,
  WarehouseItem,
  WorkflowExecutionItem,
} from "../types/api";

const STORAGE_ACCESS_KEY = "returnradar_access_token";
const STORAGE_REFRESH_KEY = "returnradar_refresh_token";
const STORAGE_USER_KEY = "returnradar_user";

export class ApiError extends Error {
  status: number;
  details: unknown;

  constructor(status: number, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

export function buildQueryString(
  params?: AnalyticsFilters | Record<string, string | number | boolean | undefined | null>
): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, val] of Object.entries(params)) {
    if (val !== undefined && val !== null && val !== "") {
      search.set(key, String(val));
    }
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

export function getStoredTokens(): { access: string | null; refresh: string | null } {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: window.localStorage.getItem(STORAGE_ACCESS_KEY),
    refresh: window.localStorage.getItem(STORAGE_REFRESH_KEY),
  };
}

export function saveAuthSession(tokenRes: TokenResponse): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_ACCESS_KEY, tokenRes.access_token);
  window.localStorage.setItem(STORAGE_REFRESH_KEY, tokenRes.refresh_token);
  window.localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(tokenRes.user));
}

export function getStoredUser(): UserProfile | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(STORAGE_USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserProfile;
  } catch {
    return null;
  }
}

export function clearAuthSession(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(STORAGE_ACCESS_KEY);
  window.localStorage.removeItem(STORAGE_REFRESH_KEY);
  window.localStorage.removeItem(STORAGE_USER_KEY);
}

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  const { refresh } = getStoredTokens();
  if (!refresh) return null;

  refreshPromise = (async () => {
    try {
      const resp = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!resp.ok) {
        clearAuthSession();
        return null;
      }
      const data = (await resp.json()) as TokenResponse;
      saveAuthSession(data);
      return data.access_token;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

async function rawFetch(
  path: string,
  init: RequestInit = {},
  retryOn401 = true
): Promise<Response> {
  const { access } = getStoredTokens();
  const headers = new Headers(init.headers);
  if (access && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${access}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const resp = await fetch(path, { ...init, headers });
  if (resp.status === 401 && retryOn401 && !path.includes("/auth/login")) {
    const newAccess = await attemptTokenRefresh();
    if (newAccess) {
      headers.set("Authorization", `Bearer ${newAccess}`);
      return fetch(path, { ...init, headers });
    }
  }
  return resp;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const resp = await rawFetch(path, init);
  if (!resp.ok) {
    let payload: unknown = null;
    let message = `Request failed (${resp.status})`;
    try {
      payload = await resp.json();
      if (
        payload &&
        typeof payload === "object" &&
        "detail" in payload &&
        typeof (payload as { detail: unknown }).detail === "string"
      ) {
        message = (payload as { detail: string }).detail;
      }
    } catch {
      // keep status message
    }
    throw new ApiError(resp.status, message, payload);
  }
  if (resp.status === 204) return undefined as T;
  return (await resp.json()) as T;
}

async function downloadBlob(path: string): Promise<Blob> {
  const resp = await rawFetch(path, { method: "GET" });
  if (!resp.ok) {
    throw new ApiError(resp.status, `Download failed (${resp.status})`);
  }
  return resp.blob();
}

export const apiClient = {
  request,
  downloadBlob,

  auth: {
    login: (email: string, password: string) =>
      request<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }),
    me: () => request<UserProfile>("/api/v1/auth/me"),
    changePassword: (current_password: string, new_password: string) =>
      request<{ message: string }>("/api/v1/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password, new_password }),
      }),
  },

  dashboard: {
    overview: (filters?: AnalyticsFilters) =>
      request<DashboardOverviewResponse>(
        `/api/v1/dashboard/overview${buildQueryString(filters)}`
      ),
  },

  analytics: {
    filters: () => request<FilterOptionsResponse>("/api/v1/analytics/filters"),
    reasons: (filters?: AnalyticsFilters) =>
      request<ReasonAnalyticsResponse>(`/api/v1/analytics/reasons${buildQueryString(filters)}`),
    products: (filters?: AnalyticsFilters) =>
      request<ProductAnalyticsResponse>(
        `/api/v1/analytics/products${buildQueryString(filters)}`
      ),
    productDetail: (productId: string) =>
      request<ProductDrilldownResponse>(`/api/v1/analytics/products/${productId}`),
    customers: (filters?: AnalyticsFilters) =>
      request<CustomerIntelligenceResponse>(
        `/api/v1/analytics/customers${buildQueryString(filters)}`
      ),
    customerDetail: (customerId: string) =>
      request<CustomerHistoryResponse>(`/api/v1/analytics/customers/${customerId}`),
    suppliers: (filters?: AnalyticsFilters) =>
      request<SupplierAnalyticsResponse>(
        `/api/v1/analytics/suppliers${buildQueryString(filters)}`
      ),
    financials: (period: "daily" | "weekly" | "monthly" = "monthly", filters?: AnalyticsFilters) =>
      request<FinancialAnalyticsResponse>(
        `/api/v1/analytics/financials${buildQueryString({ ...filters, period })}`
      ),
    trends: (granularity: "daily" | "weekly" | "monthly" = "monthly", filters?: AnalyticsFilters) =>
      request<TrendAnalyticsResponse>(
        `/api/v1/analytics/trends${buildQueryString({ ...filters, granularity })}`
      ),
  },

  returns: {
    list: (params?: {
      limit?: number;
      offset?: number;
      status?: string;
      reason_code?: string;
      search?: string;
    }) => request<PaginatedResponse<ReturnRequest>>(`/api/v1/returns${buildQueryString(params)}`),
    detail: (id: string) => request<ReturnRequest>(`/api/v1/returns/${id}`),
    create: (payload: Record<string, unknown>) =>
      request<ReturnRequest>("/api/v1/returns", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    transition: (id: string, target_status: string, note?: string) =>
      request<ReturnRequest>(`/api/v1/returns/${id}/transition`, {
        method: "POST",
        body: JSON.stringify({ target_status, note }),
      }),
    listRefunds: (id: string) => request<RefundRecord[]>(`/api/v1/returns/${id}/refunds`),
    processRefund: (id: string, payload: Record<string, unknown>) =>
      request<RefundRecord>(`/api/v1/returns/${id}/refunds`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    createReplacement: (id: string, payload: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/api/v1/returns/${id}/replacement`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    createExchange: (id: string, payload: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/api/v1/returns/${id}/exchange`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  },

  catalog: {
    products: (params?: { limit?: number; offset?: number; search?: string }) =>
      request<PaginatedResponse<ProductItem>>(
        `/api/v1/catalog/products${buildQueryString(params)}`
      ),
    warehouses: () => request<WarehouseItem[]>("/api/v1/catalog/warehouses"),
    reasons: () =>
      request<Array<{ id: string; code: string; name: string; category_group: string }>>(
        "/api/v1/reasons"
      ),
  },

  orders: {
    list: (params?: { limit?: number; offset?: number }) =>
      request<PaginatedResponse<OrderItemRecord>>(`/api/v1/orders${buildQueryString(params)}`),
    customers: (params?: { limit?: number; offset?: number; search?: string }) =>
      request<PaginatedResponse<CustomerItem>>(`/api/v1/customers${buildQueryString(params)}`),
  },

  forecasting: {
    get: (params?: {
      granularity?: "daily" | "weekly" | "monthly";
      horizon?: number;
      scope_type?: "global" | "category" | "product";
      scope_id?: string;
    }) => request<ForecastingResponse>(`/api/v1/forecasting${buildQueryString(params)}`),
    run: (horizon = 8) =>
      request<Record<string, unknown>>(`/api/v1/forecasting/run?horizon=${horizon}`, {
        method: "POST",
      }),
  },

  ml: {
    benchmark: () => request<MLBenchmarkResponse>("/api/v1/ml/benchmark"),
    train: () => request<MLBenchmarkResponse>("/api/v1/ml/train", { method: "POST" }),
    predictions: (limit_orders = 25) =>
      request<MLPredictionsResponse>(`/api/v1/ml/predictions?limit_orders=${limit_orders}`),
    predict: (payload: Record<string, unknown>) =>
      request<SingleRiskPrediction>("/api/v1/ml/predict", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    generateCharts: () =>
      request<Record<string, unknown>>("/api/v1/ml/charts/generate", { method: "POST" }),
    chartBlob: (name: string) => downloadBlob(`/api/v1/ml/charts/${name}`),
  },

  anomalies: {
    list: (params?: { status?: string; severity?: string; anomaly_type?: string }) =>
      request<AnomalyListResponse>(`/api/v1/anomalies${buildQueryString(params)}`),
    scan: () => request<Record<string, unknown>>("/api/v1/anomalies/scan", { method: "POST" }),
    updateStatus: (id: string, status: string, notes?: string) =>
      request<Record<string, unknown>>(`/api/v1/anomalies/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status, notes }),
      }),
  },

  risk: {
    list: (params?: {
      subject_type?: string;
      risk_tier?: string;
      investigation_status?: string;
    }) =>
      request<RiskAssessmentListResponse>(`/api/v1/risk-assessments${buildQueryString(params)}`),
    scan: () =>
      request<Record<string, unknown>>("/api/v1/risk-assessments/scan", { method: "POST" }),
    update: (id: string, investigation_status: string, resolution_notes?: string) =>
      request<Record<string, unknown>>(`/api/v1/risk-assessments/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ investigation_status, resolution_notes }),
      }),
  },

  rootCauses: {
    get: (filters?: AnalyticsFilters) =>
      request<RootCauseResponse>(`/api/v1/root-causes${buildQueryString(filters)}`),
    byProduct: (productId: string) =>
      request<Record<string, unknown>>(`/api/v1/root-causes/products/${productId}`),
  },

  recommendations: {
    list: (params?: { category?: string; priority?: string; status?: string }) =>
      request<RecommendationListResponse>(`/api/v1/recommendations${buildQueryString(params)}`),
    generate: () =>
      request<Record<string, unknown>>("/api/v1/recommendations/generate", { method: "POST" }),
    updateStatus: (id: string, status: string) =>
      request<Record<string, unknown>>(`/api/v1/recommendations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
  },

  inspections: {
    list: (decision?: string) =>
      request<InspectionListResponse>(`/api/v1/inspections${buildQueryString({ decision })}`),
    create: (payload: Record<string, unknown>) =>
      request<Record<string, unknown>>("/api/v1/inspections", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    defects: () => request<DefectItem[]>("/api/v1/inspections/defects"),
    uploadPhoto: (inspectionId: string, file: File) => {
      const form = new FormData();
      form.append("file", file);
      return request<Record<string, unknown>>(`/api/v1/inspections/${inspectionId}/photos`, {
        method: "POST",
        body: form,
      });
    },
  },

  logistics: {
    overview: () => request<LogisticsOverviewResponse>("/api/v1/logistics"),
    createShipment: (payload: Record<string, unknown>) =>
      request<Record<string, unknown>>("/api/v1/logistics/shipments", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    updateStatus: (id: string, status: string, failure_reason?: string) =>
      request<Record<string, unknown>>(`/api/v1/logistics/shipments/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status, failure_reason }),
      }),
  },

  feedback: {
    get: (params?: { product_id?: string; sentiment_label?: string; complaint_category?: string }) =>
      request<FeedbackAnalyticsResponse>(`/api/v1/feedback${buildQueryString(params)}`),
    submit: (payload: Record<string, unknown>) =>
      request<Record<string, unknown>>("/api/v1/feedback", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    score: (text: string, rating?: number) =>
      request<{
        sentiment_label: string;
        sentiment_score: number;
        complaint_category: string;
        keywords: string[];
      }>("/api/v1/feedback/score", {
        method: "POST",
        body: JSON.stringify({ text, rating }),
      }),
    reclassify: () =>
      request<Record<string, unknown>>("/api/v1/feedback/reclassify", { method: "POST" }),
  },

  policies: {
    list: () => request<ReturnPolicy[]>("/api/v1/policies"),
    create: (payload: Record<string, unknown>) =>
      request<ReturnPolicy>("/api/v1/policies", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    update: (id: string, payload: Record<string, unknown>) =>
      request<ReturnPolicy>(`/api/v1/policies/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    versions: (id: string) => request<PolicyVersion[]>(`/api/v1/policies/${id}/versions`),
    violations: () => request<PolicyViolation[]>("/api/v1/policies/violations"),
    resolveViolation: (id: string) =>
      request<PolicyViolation>(`/api/v1/policies/violations/${id}/resolve`, {
        method: "PATCH",
      }),
    evaluate: (payload: Record<string, unknown>) =>
      request<Record<string, unknown>>("/api/v1/policies/evaluate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  },

  reports: {
    preview: (report_type: string, filters?: AnalyticsFilters) =>
      request<ReportPreviewResponse>(
        `/api/v1/reports/preview${buildQueryString({ ...filters, report_type })}`
      ),
    exportFile: (report_type: string, format: "csv" | "xlsx" | "pdf", filters?: AnalyticsFilters) =>
      downloadBlob(`/api/v1/reports/export${buildQueryString({ ...filters, report_type, format })}`),
  },

  notifications: {
    list: (params?: { unread_only?: boolean; alert_type?: string; severity?: string }) =>
      request<NotificationListResponse>(`/api/v1/notifications${buildQueryString(params)}`),
    evaluate: () =>
      request<Record<string, unknown>>("/api/v1/notifications/evaluate", { method: "POST" }),
    markRead: (id: string) =>
      request<Record<string, unknown>>(`/api/v1/notifications/${id}/read`, { method: "PATCH" }),
    markAllRead: () =>
      request<Record<string, unknown>>("/api/v1/notifications/read-all", { method: "POST" }),
    workflows: () =>
      request<{ total: number; items: WorkflowExecutionItem[] }>("/api/v1/notifications/workflows"),
    runWorkflow: (workflow_name: string) =>
      request<Record<string, unknown>>("/api/v1/notifications/workflows/run", {
        method: "POST",
        body: JSON.stringify({ workflow_name }),
      }),
  },

  admin: {
    users: (params?: { limit?: number; offset?: number }) =>
      request<PaginatedResponse<UserProfile>>(`/api/v1/admin/users${buildQueryString(params)}`),
    createUser: (payload: Record<string, unknown>) =>
      request<UserProfile>("/api/v1/admin/users", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    updateUser: (id: string, payload: Record<string, unknown>) =>
      request<UserProfile>(`/api/v1/admin/users/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    roles: () => request<RoleSummary[]>("/api/v1/admin/roles"),
    auditLogs: (params?: { limit?: number; offset?: number; action?: string }) =>
      request<PaginatedResponse<AuditLogItem>>(
        `/api/v1/admin/audit-logs${buildQueryString(params)}`
      ),
    backups: () =>
      request<{ total: number; items: BackupSnapshotSummary[] }>("/api/v1/admin/backup"),
    createBackup: () =>
      request<BackupSnapshotSummary>("/api/v1/admin/backup", { method: "POST" }),
    downloadBackup: (filename: string) =>
      downloadBlob(`/api/v1/admin/backup/${encodeURIComponent(filename)}/download`),
    verifyBackup: (filename: string) =>
      request<BackupVerificationResult>("/api/v1/admin/backup/verify", {
        method: "POST",
        body: JSON.stringify({ filename }),
      }),
  },
};
