export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department?: string | null;
  is_active: boolean;
  permissions: string[];
  last_login_at?: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: UserProfile;
}

export interface RoleSummary {
  id: string;
  name: string;
  description?: string | null;
  is_system: boolean;
  permissions: string[];
}

export interface AuditLogItem {
  id: string;
  actor_user_id?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  ip_address?: string | null;
  details?: Record<string, unknown> | null;
  notes?: string | null;
  created_at: string;
}

export interface AnalyticsFilters {
  date_from?: string;
  date_to?: string;
  product_id?: string;
  category_id?: string;
  brand_id?: string;
  supplier_id?: string;
  customer_id?: string;
  status?: string;
  reason_code?: string;
  sales_channel?: string;
}

export interface FilterOptionItem {
  value: string;
  label: string;
}

export interface FilterOptionsResponse {
  categories: FilterOptionItem[];
  brands: FilterOptionItem[];
  suppliers: FilterOptionItem[];
  products: FilterOptionItem[];
  statuses: string[];
  reasons: FilterOptionItem[];
  channels: string[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
  has_more?: boolean;
}

export interface ReturnItem {
  id: string;
  order_item_id: string;
  product_id: string;
  reason_id: string;
  quantity: number;
  unit_price: number | string;
  condition_reported: string;
  batch_code?: string | null;
  recovery_value: number | string;
  processing_cost: number | string;
  restocked_qty: number;
}

export interface ReturnRequest {
  id: string;
  return_number: string;
  order_id: string;
  customer_id: string;
  primary_reason_id?: string | null;
  assigned_agent_id?: string | null;
  status: string;
  resolution_type: string;
  requested_at: string;
  approved_at?: string | null;
  completed_at?: string | null;
  processing_hours?: number | string | null;
  policy_eligible: boolean;
  policy_override_reason?: string | null;
  documentation_files?: Array<Record<string, unknown>> | null;
  status_history?: Array<Record<string, unknown>> | null;
  notes?: string | null;
  items: ReturnItem[];
}

export interface RefundRecord {
  id: string;
  return_request_id: string;
  amount: number | string;
  currency: string;
  refund_method: string;
  restocking_fee: number | string;
  shipping_deducted: number | string;
  processing_cost: number | string;
  status: string;
  processed_at?: string | null;
  reference_number: string;
}

export interface ReasonDistributionItem {
  reason_code: string;
  reason_name: string;
  category_group: string;
  owner_domain: string;
  is_preventable: boolean;
  count: number;
  returned_value: number;
}

export interface ProductLeaderboardRow {
  product_id: string;
  sku: string;
  name: string;
  category: string;
  brand: string;
  supplier: string;
  batch_code?: string | null;
  unit_price: number;
  sold_units: number;
  returned_units: number;
  return_rate_pct: number;
  return_trend_delta_pct: number;
  gross_revenue: number;
  returned_value: number;
  net_return_loss: number;
  net_profit: number;
  defect_count: number;
  quality_return_units: number;
  average_rating: number;
  top_reason: string;
  needs_investigation: boolean;
}

export interface SupplierScorecardRow {
  supplier_id: string;
  code: string;
  name: string;
  region: string;
  lead_time_days: number;
  sold_units: number;
  returned_units: number;
  return_rate_pct: number;
  defect_count: number;
  defect_rate_pct: number;
  returned_value: number;
  performance_score: number;
  status_tier: string;
  top_return_reason: string;
  reasons_breakdown: Array<{ reason: string; count: number }>;
  monthly_trend: Array<{ month: string; returns: number }>;
  recommendation: string;
}

export interface DashboardOverviewResponse {
  kpis: {
    total_orders: number;
    total_returned_orders: number;
    total_returned_products: number;
    overall_return_rate_pct: number;
    refund_expenditure: number;
    avg_processing_time_hours: number;
    most_returned_category: string;
    highest_return_product: string;
    most_common_return_reason: string;
    predicted_return_volume_30d: number;
  };
  charts: {
    return_rate_trend: Array<{
      period: string;
      orders: number;
      returned_units: number;
      return_rate_pct: number;
    }>;
    reason_distribution: ReasonDistributionItem[];
    product_comparison: ProductLeaderboardRow[];
    category_analysis: Array<{
      category: string;
      sold_units: number;
      returned_units: number;
      return_rate_pct: number;
      net_loss: number;
    }>;
    supplier_performance: SupplierScorecardRow[];
    customer_segmentation: Array<{
      segment: string;
      customer_count: number;
      total_orders?: number;
      total_returns?: number;
      return_rate_pct?: number;
      avg_return_rate_pct?: number;
      net_clv_total?: number;
      returned_value?: number;
      total_returned_value?: number;
    }>;
    financial_impact: {
      gross_returned_value: number;
      refund_expenditure: number;
      recoverable_inventory_value: number;
      processing_cost: number;
      net_economic_impact: number;
    };
    actual_vs_predicted: Array<{
      date: string;
      actual_returns: number | null;
      predicted_returns: number;
      lower_bound: number;
      upper_bound: number;
      is_forecast: boolean;
    }>;
  };
}

export interface ReasonAnalyticsResponse {
  total_returned_units: number;
  preventable_units: number;
  preventable_share_pct: number;
  distribution: Array<ReasonDistributionItem & { share_pct?: number }>;
  category_breakdown: Array<{
    category: string;
    total_returned_units: number;
    top_reason: string;
    top_reason_count: number;
    reasons: Array<{ reason: string; count: number }>;
  }>;
  product_breakdown: Array<{
    sku: string;
    product_name: string;
    reason: string;
    count: number;
  }>;
  monthly_trends: Array<{ month: string; total: number; by_reason: Record<string, number> }>;
  recurring_issues: Array<{
    reason_code: string;
    reason_name: string;
    owner_domain: string;
    recent_30d_count: number;
    prior_30d_count: number;
    growth_pct: number;
    share_pct: number;
    is_preventable: boolean;
  }>;
}

export interface TrendAnalyticsResponse {
  granularity: string;
  series: Array<{
    period: string;
    sold_units: number;
    returned_units: number;
    return_rate_pct: number;
    returned_value: number;
  }>;
  weekday_seasonality: Array<{ day: string; returned_units: number }>;
  festival_comparison: {
    peak_holiday_months_returns: number;
    regular_months_returns: number;
  };
  launch_cohort_analysis: {
    first_60_days_returns: number;
    mature_sku_returns: number;
  };
  period_comparison: {
    current_30d_returned: number;
    prior_30d_returned: number;
    current_30d_return_rate_pct: number;
    prior_30d_return_rate_pct: number;
    rate_delta_pct: number;
  };
  category_trends: Array<{ month: string; categories: Record<string, number> }>;
}

export interface ProductAnalyticsResponse {
  products: ProductLeaderboardRow[];
  highest_return_products: ProductLeaderboardRow[];
  lowest_return_products: ProductLeaderboardRow[];
  rising_return_products: ProductLeaderboardRow[];
  recurring_defect_products: ProductLeaderboardRow[];
  investigation_candidates: ProductLeaderboardRow[];
  category_comparisons: Array<{
    category: string;
    sold_units: number;
    returned_units: number;
    return_rate_pct: number;
    returned_value: number;
  }>;
  brand_comparisons: Array<{
    brand: string;
    sold_units: number;
    returned_units: number;
    return_rate_pct: number;
    returned_value: number;
  }>;
}

export interface ProductDrilldownResponse {
  summary: ProductLeaderboardRow;
  return_history: Array<{
    return_number: string;
    status: string;
    requested_at: string;
    quantity: number;
    condition_reported: string;
    reason: string;
  }>;
}

export interface CustomerIntelligenceRow {
  customer_id: string;
  external_ref: string;
  full_name: string;
  email: string;
  phone?: string | null;
  region: string;
  segment: string;
  total_orders: number;
  total_returns: number;
  return_rate_pct: number;
  gross_clv: number;
  returned_value: number;
  net_clv: number;
  top_return_reason: string;
  satisfaction_indicator: number;
  risk_indicator_level: string;
  explainable_indicators: string[];
  automated_action_taken: string;
}

export interface CustomerIntelligenceResponse {
  customers: CustomerIntelligenceRow[];
  repeat_returners: CustomerIntelligenceRow[];
  segmentation: Array<{
    segment: string;
    customer_count: number;
    total_orders: number;
    total_returns: number;
    return_rate_pct: number;
    net_clv_total: number;
    returned_value: number;
  }>;
  summary: {
    active_customers: number;
    repeat_returner_count: number;
    review_recommended_count: number;
  };
}

export interface CustomerHistoryResponse {
  profile: CustomerIntelligenceRow;
  return_history: Array<{
    return_number: string;
    status: string;
    resolution_type: string;
    requested_at: string;
    reason: string;
  }>;
}

export interface SupplierAnalyticsResponse {
  suppliers: SupplierScorecardRow[];
  batch_analysis: Array<{
    supplier_id: string;
    supplier_name: string;
    batch_code: string;
    returned_units: number;
    quality_issues: number;
    defect_count: number;
    affected_skus: string[];
  }>;
  flagged_suppliers: SupplierScorecardRow[];
}

export interface FinancialAnalyticsResponse {
  summary: {
    gross_revenue: number;
    gross_margin: number;
    total_returned_product_value: number;
    refund_expenditure: number;
    pending_refund_exposure: number;
    restocking_fees_recovered: number;
    replacement_costs: number;
    return_shipping_expenses: number;
    reverse_logistics_costs: number;
    return_processing_costs: number;
    recoverable_inventory_value: number;
    gross_cash_outflow: number;
    net_economic_impact: number;
    inventory_recovery_rate_pct: number;
    margin_erosion_pct: number;
  };
  category_breakdown: Array<{
    category: string;
    returned_value: number;
    recoverable_value: number;
    processing_cost: number;
    net_impact: number;
  }>;
  product_breakdown: Array<{
    sku: string;
    product_name: string;
    category: string;
    returned_units: number;
    returned_value: number;
    recoverable_value: number;
    processing_cost: number;
    net_impact: number;
  }>;
  recovery_by_disposition: Record<string, number>;
  timeseries: Array<{
    period: string;
    gross_revenue: number;
    returned_value: number;
    refund_expenditure: number;
    recoverable_value: number;
    shipping_and_processing_cost: number;
    net_economic_impact: number;
    net_impact_pct_of_revenue: number;
  }>;
  period: string;
}

export interface ForecastingResponse {
  granularity: string;
  scope_type: string;
  scope_id: string;
  model_name: string;
  metrics: {
    mae: number;
    rmse: number;
    smape_pct: number;
  };
  actual_vs_predicted: Array<{
    date: string;
    actual_returns: number | null;
    predicted_returns: number;
    lower_bound: number;
    upper_bound: number;
    is_forecast: boolean;
  }>;
  forecast: Array<{
    date: string;
    predicted_returns: number;
    lower_bound: number;
    upper_bound: number;
  }>;
  predicted_horizon_total: number;
  category_forecasts?: Array<{
    category_id: string;
    category: string;
    predicted_horizon_total: number;
    model_name: string;
  }>;
}

export interface MLBenchmarkResponse {
  selected_model: string;
  model_version: string;
  trained_at: string;
  train_samples: number;
  validation_samples: number;
  positive_rate_train: number;
  positive_rate_val: number;
  uncertainty_halfwidth: number;
  benchmarks: Array<{
    model_name: string;
    roc_auc: number;
    pr_auc: number;
    f1: number;
    precision: number;
    recall: number;
    accuracy: number;
    brier_score: number;
  }>;
  feature_importance: Array<{ feature: string; importance: number }>;
}

export interface SingleRiskPrediction {
  entity_type: string;
  entity_id: string;
  product_id: string;
  sku?: string;
  product_name?: string;
  order_number?: string;
  model_name: string;
  model_version: string;
  predicted_probability: number;
  risk_category: string;
  confidence_interval: [number, number];
  contributing_factors: Array<{
    feature: string;
    label: string;
    observed_value?: number;
    probability_impact: number;
    direction: string;
  }>;
  predicted_at: string;
}

export interface MLPredictionsResponse {
  model_metadata: MLBenchmarkResponse;
  product_risk_rankings: SingleRiskPrediction[];
  order_risk_rankings: SingleRiskPrediction[];
}

export interface AnomalyRecordItem {
  id: string;
  anomaly_type: string;
  entity_type: string;
  entity_id: string;
  severity: string;
  anomaly_score: number;
  expected_value?: number | null;
  observed_value?: number | null;
  explanation: string;
  details?: Record<string, unknown> | null;
  status: string;
  detected_at: string;
}

export interface AnomalyListResponse {
  total: number;
  all_count: number;
  open_count: number;
  severity_breakdown: Record<string, number>;
  type_breakdown: Record<string, number>;
  items: AnomalyRecordItem[];
}

export interface RiskAssessmentItem {
  id: string;
  subject_type: string;
  subject_id: string;
  subject: {
    id: string;
    label: string;
    email?: string;
    phone?: string | null;
    segment?: string;
  };
  risk_score: number;
  risk_tier: string;
  signals: Array<{
    signal: string;
    weight: number;
    observed: number;
    baseline: number;
    detail: string;
  }>;
  explanation: string;
  investigation_status: string;
  assigned_investigator_id?: string | null;
  resolution_notes?: string | null;
  updated_at: string;
}

export interface RiskAssessmentListResponse {
  total: number;
  all_count: number;
  tier_breakdown: Record<string, number>;
  status_breakdown: Record<string, number>;
  items: RiskAssessmentItem[];
}

export interface RootCauseResponse {
  summary: {
    total_returned_units_analyzed: number;
    preventable_returned_units: number;
    preventable_share_pct: number;
    top_systemic_driver: string;
    dimensions_evaluated: number;
  };
  root_cause_dimensions: Array<{
    dimension: string;
    label: string;
    severity: string;
    affected_returns: number;
    share_of_returns_pct: number;
    financial_impact: number;
    evidence: Record<string, unknown>;
    explanation: string;
    recommended_action: string;
  }>;
  category_root_causes: Array<{
    category: string;
    dominant_dimension: string;
    total_returned: number;
    breakdown: Record<string, number>;
  }>;
  product_root_causes: Array<{
    product_id: string;
    sku: string;
    product_name: string;
    category: string;
    supplier: string;
    batch_code?: string | null;
    returned_units: number;
    net_impact: number;
    primary_root_cause: string;
    secondary_root_cause?: string | null;
    has_sizing_chart: boolean;
    description_accuracy_score: number;
  }>;
}

export interface RecommendationItem {
  id: string;
  problem_title: string;
  category: string;
  target_entity_type: string;
  target_entity_id: string;
  evidence: Record<string, unknown>;
  recommended_action: string;
  potential_impact: string;
  priority: string;
  status: string;
  assigned_to_user_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface RecommendationListResponse {
  total: number;
  all_count: number;
  priority_breakdown: Record<string, number>;
  status_breakdown: Record<string, number>;
  category_breakdown: Record<string, number>;
  items: RecommendationItem[];
}

export interface InspectionItem {
  id: string;
  return_request_id: string;
  return_item_id: string;
  inspector_id?: string | null;
  condition_grade: string;
  qc_decision: string;
  restock_eligible: boolean;
  repair_eligible: boolean;
  disposal_required: boolean;
  recovery_estimate: number | string;
  photo_paths?: string[] | null;
  notes?: string | null;
  inspected_at: string;
}

export interface DefectItem {
  id: string;
  product_id: string;
  supplier_id: string;
  inspection_id?: string | null;
  defect_code: string;
  severity: string;
  batch_code?: string | null;
  description?: string | null;
  created_at: string;
}

export interface InspectionListResponse {
  items: InspectionItem[];
  summary: {
    total_inspections: number;
    restock_count: number;
    repair_count: number;
    dispose_count: number;
    quarantine_count: number;
    total_recovery_estimate: number;
  };
}

export interface ShipmentItem {
  id: string;
  return_request_id: string;
  warehouse_id?: string | null;
  tracking_number: string;
  courier: string;
  status: string;
  pickup_scheduled_at?: string | null;
  picked_up_at?: string | null;
  received_at?: string | null;
  pickup_failed: boolean;
  failure_reason?: string | null;
  shipping_cost: number | string;
  reverse_logistics_cost: number | string;
  transit_hours?: number | string | null;
}

export interface LogisticsOverviewResponse {
  shipments: ShipmentItem[];
  courier_performance: Array<{
    courier: string;
    shipments: number;
    received: number;
    failed_pickups: number;
    pickup_failure_rate_pct: number;
    avg_transit_hours: number;
    total_shipping_cost: number;
    total_reverse_logistics_cost: number;
    avg_cost_per_shipment: number;
  }>;
  warehouse_receiving: Array<{ warehouse: string; shipments: number }>;
  summary: {
    total_shipments: number;
    failed_pickups: number;
    pickup_failure_rate_pct: number;
    total_logistics_spend: number;
  };
}

export interface FeedbackAnalyticsResponse {
  summary: {
    total_feedback: number;
    total_reviews: number;
    negative_count: number;
    neutral_count: number;
    positive_count: number;
    negative_feedback_pct: number;
    avg_sentiment_score: number;
    avg_review_rating: number;
  };
  complaint_breakdown: Array<{
    complaint_category: string;
    count: number;
    avg_sentiment: number;
  }>;
  product_dissatisfaction: Array<{
    product_id: string;
    sku: string;
    product_name: string;
    category: string;
    feedback_count: number;
    negative_count: number;
    negative_share_pct: number;
    avg_sentiment: number;
    avg_review_rating?: number | null;
    top_complaint_theme: string;
  }>;
  monthly_trends: Array<{
    month: string;
    negative: number;
    neutral: number;
    positive: number;
    total: number;
    negative_rate_pct: number;
  }>;
  feedback_items: Array<{
    id: string;
    product_id: string;
    sku: string;
    product_name: string;
    category: string;
    feedback_text: string;
    sentiment_label: string;
    sentiment_score: number;
    complaint_category: string;
    channel: string;
    created_at: string;
  }>;
  review_items: Array<{
    id: string;
    product_id: string;
    sku: string;
    product_name: string;
    rating: number;
    title?: string | null;
    review_text: string;
    sentiment_label: string;
    sentiment_score: number;
    verified_purchase: boolean;
    reviewed_at: string;
  }>;
}

export interface ReturnPolicy {
  id: string;
  name: string;
  scope: string;
  category_id?: string | null;
  product_id?: string | null;
  return_window_days: number;
  allow_refund: boolean;
  allow_exchange: boolean;
  allow_replacement: boolean;
  restocking_fee_pct: number | string;
  required_condition: string;
  active_version: number;
  is_active: boolean;
}

export interface PolicyVersion {
  id: string;
  policy_id: string;
  version_number: number;
  config_snapshot: Record<string, unknown>;
  changed_by_user_id?: string | null;
  change_reason?: string | null;
  created_at: string;
}

export interface PolicyViolation {
  id: string;
  return_request_id: string;
  policy_id?: string | null;
  violation_type: string;
  severity: string;
  details: string;
  resolved: boolean;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  alert_type: string;
  severity: string;
  title: string;
  message: string;
  entity_type?: string | null;
  entity_id?: string | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  total: number;
  unread_count: number;
  severity_breakdown: Record<string, number>;
  items: NotificationItem[];
}

export interface WorkflowExecutionItem {
  id: string;
  workflow_name: string;
  trigger_type: string;
  status: string;
  started_at: string;
  completed_at?: string | null;
  items_processed: number;
  summary?: Record<string, unknown> | null;
}

export interface ReportPreviewResponse {
  report_type: string;
  title: string;
  generated_at: string;
  kpis: Record<string, string | number>;
  sections: Array<{
    name: string;
    columns: string[];
    rows: Array<Array<string | number>>;
  }>;
}

export interface ProductItem {
  id: string;
  sku: string;
  name: string;
  category_id: string;
  brand_id: string;
  supplier_id: string;
  batch_code?: string | null;
  unit_price: number | string;
  unit_cost: number | string;
  average_rating: number | string;
  description_accuracy_score: number | string;
  has_sizing_chart: boolean;
  is_returnable: boolean;
}

export interface OrderItemRecord {
  id: string;
  order_number: string;
  customer_id: string;
  sales_channel: string;
  shipping_carrier: string;
  order_date: string;
  delivery_duration_days?: number | null;
  total_amount: number | string;
  status: string;
  items: Array<{
    id: string;
    product_id: string;
    quantity: number;
    unit_price: number | string;
    line_total: number | string;
  }>;
}

export interface CustomerItem {
  id: string;
  external_ref: string;
  email: string;
  full_name: string;
  phone?: string | null;
  region: string;
  segment: string;
  lifetime_value: number | string;
}

export interface WarehouseItem {
  id: string;
  code: string;
  name: string;
  region: string;
}

export interface BackupSnapshotSummary {
  filename: string;
  created_at: string;
  created_by?: string | null;
  size_bytes: number;
  total_records: number;
  sha256_checksum: string;
  table_counts?: Record<string, number>;
}

export interface BackupVerificationResult {
  valid: boolean;
  filename?: string;
  expected_checksum: string;
  actual_checksum: string;
  counts_match: boolean;
  total_records: number;
}
