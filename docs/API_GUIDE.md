# ReturnRadar API Reference Guide

- **OpenAPI / Swagger UI**: `GET /docs` (and `GET /redoc`, `GET /openapi.json`)
- **API Prefix**: `/api/v1` (Total registered endpoint paths: **88**)
- **Authentication**: Bearer JWT (`Authorization: Bearer <access_token>`) issued via `POST /api/v1/auth/login` and rotated via `POST /api/v1/auth/refresh`.
- **RBAC Enforcement**: Routes validate granular permission grants (`analytics:read`, `financials:read`, `customers:pii_read`, `returns:read`, `returns:write`, `ml:run`, `inspections:write`, `policies:admin`, `reports:export`, `admin:users`, `admin:backup`).
- **Response Headers**:
  - `X-Correlation-ID`, `X-RateLimit-Remaining`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`.
  - `X-Cache: HIT|MISS` on `/api/v1/dashboard/overview` when Redis is enabled.
  - `Cache-Control: no-store` and `Pragma: no-cache` on `/api/v1/auth/*` and `/api/v1/admin/*`.

## Registered Endpoints (88 Paths)

### System & Authentication
| Method(s) | Path | Notes |
|---|---|---|
| `GET` | `/health`, `/api/v1/health` | Service status & environment |
| `POST` | `/api/v1/auth/login` | Issue JWT access & refresh pair |
| `POST` | `/api/v1/auth/refresh` | Exchange refresh token |
| `GET` | `/api/v1/auth/me` | Active profile & permission list |
| `POST` | `/api/v1/auth/change-password` | Argon2id password rotation |
| `POST` | `/api/v1/auth/logout` | Audit-logged sign out |

### Administration & Backups
| Method(s) | Path | Notes |
|---|---|---|
| `GET, POST` | `/api/v1/admin/users` | Paginated user directory & creation (`admin:users`) |
| `PATCH` | `/api/v1/admin/users/{user_id}` | Role, department, active state update |
| `GET` | `/api/v1/admin/roles` | RBAC roles and permission grants |
| `GET` | `/api/v1/admin/audit-logs` | Immutable security audit trail |
| `GET, POST` | `/api/v1/admin/backup` | List or generate SHA-256 JSON snapshot (`admin:backup`) |
| `GET` | `/api/v1/admin/backup/{filename}/download` | Download persisted snapshot archive |
| `POST` | `/api/v1/admin/backup/verify` | Verify SHA-256 digest & record counts |

### Dashboard & BI Analytics
All analytics routes accept global query filters: `date_from`, `date_to`, `product_id`, `category_id`, `brand_id`, `supplier_id`, `customer_id`, `status`, `reason_code`, `sales_channel`.

| Method(s) | Path |
|---|---|
| `GET` | `/api/v1/dashboard/overview` |
| `GET` | `/api/v1/analytics/filters` |
| `GET` | `/api/v1/analytics/reasons` |
| `GET` | `/api/v1/analytics/products` |
| `GET` | `/api/v1/analytics/products/{product_id}` |
| `GET` | `/api/v1/analytics/customers` |
| `GET` | `/api/v1/analytics/customers/{customer_id}` |
| `GET` | `/api/v1/analytics/suppliers` |
| `GET` | `/api/v1/analytics/suppliers/{supplier_id}` |
| `GET` | `/api/v1/analytics/financials` |
| `GET` | `/api/v1/analytics/trends` |

### Catalog, Orders, Customers & Returns Operations
| Method(s) | Path |
|---|---|
| `GET, POST` | `/api/v1/catalog/categories`, `/api/v1/catalog/brands`, `/api/v1/catalog/suppliers`, `/api/v1/catalog/products`, `/api/v1/catalog/warehouses` |
| `GET, PUT` | `/api/v1/catalog/inventory` |
| `POST` | `/api/v1/catalog/inventory/recover` |
| `GET, POST` | `/api/v1/customers` |
| `GET, POST` | `/api/v1/orders`, `GET /api/v1/orders/{order_id}` |
| `GET, POST` | `/api/v1/reasons`, `POST /api/v1/reasons/classify` |
| `GET, POST` | `/api/v1/returns`, `GET /api/v1/returns/{return_id}` |
| `POST` | `/api/v1/returns/{return_id}/transition` |
| `GET, POST` | `/api/v1/returns/{return_id}/refunds`, `/replacements`, `/exchanges`, `/documents` |

### Policies, QC Inspections & Reverse Logistics
| Method(s) | Path |
|---|---|
| `GET, POST` | `/api/v1/policies`, `PATCH /api/v1/policies/{policy_id}` |
| `GET` | `/api/v1/policies/{policy_id}/versions` |
| `POST` | `/api/v1/policies/evaluate` |
| `GET` | `/api/v1/policies/violations`, `PATCH /api/v1/policies/violations/{violation_id}/resolve` |
| `GET, POST` | `/api/v1/inspections` |
| `GET` | `/api/v1/inspections/defects` |
| `POST` | `/api/v1/inspections/{inspection_id}/photos` |
| `GET` | `/api/v1/logistics` |
| `POST` | `/api/v1/logistics/shipments` |
| `PATCH` | `/api/v1/logistics/shipments/{shipment_id}/status` |

### Machine Learning, Root Cause, Feedback, Reporting & Automation
| Method(s) | Path |
|---|---|
| `GET` | `/api/v1/ml/benchmark`, `/api/v1/ml/predictions`, `/api/v1/ml/charts/{chart_name}` |
| `POST` | `/api/v1/ml/train`, `/api/v1/ml/predict`, `/api/v1/ml/charts/generate` |
| `GET, POST` | `/api/v1/forecasting`, `POST /api/v1/forecasting/run` |
| `GET` | `/api/v1/anomalies`, `POST /api/v1/anomalies/scan`, `PATCH /api/v1/anomalies/{anomaly_id}/status` |
| `GET` | `/api/v1/risk-assessments`, `POST /api/v1/risk-assessments/scan`, `PATCH /api/v1/risk-assessments/{assessment_id}` |
| `GET` | `/api/v1/root-causes`, `GET /api/v1/root-causes/products/{product_id}` |
| `GET` | `/api/v1/recommendations`, `POST /api/v1/recommendations/generate`, `PATCH /api/v1/recommendations/{recommendation_id}` |
| `GET, POST` | `/api/v1/feedback`, `POST /api/v1/feedback/score`, `POST /api/v1/feedback/reclassify` |
| `GET` | `/api/v1/reports/preview`, `GET /api/v1/reports/export` |
| `GET` | `/api/v1/notifications`, `POST /api/v1/notifications/evaluate`, `PATCH /api/v1/notifications/{notification_id}/read`, `POST /api/v1/notifications/read-all` |
| `GET` | `/api/v1/notifications/workflows`, `GET /api/v1/notifications/workflows/schedule` |
| `POST` | `/api/v1/notifications/workflows/run`, `POST /api/v1/notifications/workflows/run-scheduled-cycle` |
