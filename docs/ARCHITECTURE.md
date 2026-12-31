# ReturnRadar Architecture

**ReturnRadar** is an enterprise SaaS platform for product return analytics, reverse logistics operations, quality control, and explainable ML risk intelligence.

## System Topology

```mermaid
flowchart LR
    UI["React 18 + TypeScript + Vite SPA (20 Routes)"] -->|"REST JSON / JWT Bearer"| API["FastAPI API Gateway (/api/v1)"]
    API --> MW["Middleware: CORS + RateLimit + Security Headers + Correlation ID"]
    API --> RBAC["RBAC & PII Policy Enforcement"]
    API --> SVC["Domain Services & ML Engines"]
    SVC --> PG["PostgreSQL 16 (35 Tables + Composite Indexes)"]
    SVC -->|"TTL Cache + Write Invalidation"| REDIS["Redis 7 Cache & Rate Limit Store"]
    SCHED["Background AutomationScheduler"] -->|"Periodic Alert & Digest Cycle"| SVC
    SVC --> ART["Artifacts: Joblib Models, Matplotlib PNGs, PDF/XLSX Exports, SHA-256 Backups"]
```

## Backend Modular Architecture (`backend/app`)

| Layer | Responsibility | Key Modules |
|---|---|---|
| Core Infrastructure | Settings, SQLAlchemy engine/sessions, Argon2id/JWT, RBAC, rate limiting, Redis cache | `core/config.py`, `core/database.py`, `core/security.py`, `core/rbac.py`, `core/rate_limit.py`, `core/redis_client.py` |
| API Routers (`api/v1/`) | Input validation (Pydantic v2), RBAC permission guards, HTTP pagination & headers | `auth.py`, `admin.py`, `catalog.py`, `orders.py`, `returns.py`, `reasons.py`, `analytics.py`, `dashboard.py`, `inspections.py`, `logistics.py`, `policies.py`, `ml.py`, `forecasting.py`, `anomalies.py`, `risk.py`, `root_causes.py`, `recommendations.py`, `feedback.py`, `reports.py`, `notifications.py` |
| Domain & BI Services | Return state machine, refunds/recovery accounting, BI analytics, policies, scheduling, backups | `return_service.py`, `return_workflow.py`, `refund_service.py`, `resolution_service.py`, `inventory_recovery_service.py`, `financial_analytics.py`, `dashboard_service.py`, `reason_analytics.py`, `product_analytics.py`, `customer_intelligence.py`, `supplier_analytics.py`, `trend_analytics.py`, `inspection_service.py`, `logistics_service.py`, `policy_service.py`, `root_cause_service.py`, `recommendation_service.py`, `notification_service.py`, `reporting_service.py`, `scheduler_service.py`, `backup_service.py` |
| ML & NLP Modules (`app/ml/`) | Return risk classification, time-series forecasting, anomaly detection, non-punitive risk scoring, offline sentiment | `ml_prediction_service.py`, forecasting module, `anomaly_detector.py`, `fraud_risk_engine.py`, `sentiment_nlp.py`, `evaluation_charts.py` |
| Synthetic Seeding | Deterministic synthetic data flagged `is_synthetic=True` / `SYNTHETIC_TEST_DATA` | `seeds/catalog_orders_seed.py`, `seeds/returns_ops_seed.py`, `seeds/run_seed.py` |

## Frontend Workspace Architecture (`frontend/src`)

- **Router & Shell**: `App.tsx` + `AppShell.tsx` (`ProtectedRoute`, persistent 20-route sidebar across 4 functional groups, mobile drawer, global filter bar in `GlobalFilterBar.tsx`).
- **State & Auth**: `AuthContext.tsx` (in-memory/localStorage JWT pair with silent refresh on 401 and RBAC `hasPermission` checks) and `FilterContext.tsx` (live filter hydration from `/api/v1/analytics/filters`).
- **Data Visualizations & Tables**: Responsive Recharts visualizations (`ChartCard.tsx`), accessible sortable `DataTable.tsx`, `DetailDrawer.tsx`, `KpiCard.tsx`, and `StatusBadge.tsx`.
- **Bundle Optimization**: Vite `manualChunks` (`recharts`, `router`, `icons`) keeps production JS assets modular and below 440 kB per chunk.

## Cross-Cutting Request Flow

1. **Ingress**: FastAPI attaches `X-Correlation-ID`, enforces `RateLimitMiddleware` (Redis `INCR/EXPIRE` or in-memory sliding window fallback), and injects OWASP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store` on `/auth` and `/admin`).
2. **Authorization**: `require_permissions(...)` verifies JWT claims and resolves role grants; `customers:pii_read` and `financials:read` dynamically mask or restrict PII and margin telemetry.
3. **Caching & Consistency**: `/api/v1/dashboard/overview` checks role-scoped Redis cache keys (`X-Cache: HIT|MISS`) and automatically invalidates `rr:analytics:*` upon return creation, workflow transitions, refund processing, and scheduled cycles.
