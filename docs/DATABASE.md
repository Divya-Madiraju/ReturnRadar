# ReturnRadar Database Schema (PostgreSQL 16)

ReturnRadar uses **PostgreSQL 16** managed with SQLAlchemy 2.0 ORM models (`Base.metadata`) and versioned Alembic migrations (`backend/alembic/versions/`).

- **Migrations**:
  - `fe7558e254c9_initial_schema.py`: Initialized all **35** enterprise tables, foreign keys, check constraints, and primary indexes.
  - `36ceb5d16df9_add_composite_performance_indexes.py`: Added 7 composite B-tree performance indexes for high-frequency return analytics, notification polling, refund rollups, and audit queries.

## Entity Relationship Overview

```mermaid
erDiagram
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : assigned_to
    roles ||--o{ users : assigned
    users ||--o{ audit_logs : performs

    product_categories ||--o{ products : classifies
    brands ||--o{ products : manufactures
    suppliers ||--o{ products : supplies
    warehouses ||--o{ inventory : stocks
    products ||--o{ inventory : tracked_in

    customers ||--o{ orders : places
    warehouses ||--o{ orders : fulfills
    orders ||--o{ order_items : contains
    products ||--o{ order_items : ordered_as

    orders ||--o{ return_requests : originates
    customers ||--o{ return_requests : submits
    return_reasons ||--o{ return_requests : primary_cause
    return_requests ||--o{ return_items : contains
    order_items ||--o{ return_items : returns
    products ||--o{ return_items : returned_sku
    return_reasons ||--o{ return_items : itemized_reason

    return_requests ||--o{ refunds : disburses
    return_requests ||--o{ replacements : fulfills
    return_requests ||--o{ exchanges : swaps
    return_requests ||--o{ return_shipments : ships_via
    warehouses ||--o{ return_shipments : receives
    return_requests ||--o{ product_inspections : inspects
    return_items ||--o{ product_inspections : evaluates
    product_inspections ||--o{ product_defects : logs

    return_policies ||--o{ policy_versions : versions
    return_requests ||--o{ policy_violations : triggers
    return_requests ||--o{ customer_feedback : captures
    products ||--o{ product_reviews : reviewed_in
```

## Complete 35-Table Catalog

### 1. Authentication, RBAC & Auditing (`auth.py`)
| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `roles` | 8 system and custom RBAC roles | Unique `name` |
| `permissions` | 14 granular permission codes | Unique `code` |
| `role_permissions` | Role-to-permission join table | Unique `(role_id, permission_id)` |
| `users` | Staff/operator accounts (Argon2id hashes) | Unique `email`, `ix_users_role_id` |
| `audit_logs` | Immutable security & operational audit trail | `ix_audit_logs_entity_created`, `ix_audit_logs_action_created` |

### 2. Catalog, Suppliers & Inventory (`catalog.py`)
| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `product_categories` | Hierarchical categories with default return windows | Unique `slug`/`name` |
| `brands` | Product brands & tiers | Unique `slug`/`name` |
| `suppliers` | Vendor master records & lead times | Unique `code`/`name` |
| `products` | SKU catalog with price, cost, batch code, rating & sizing metadata | `ix_products_sku`, `ix_products_cat_brand_sup`, `ix_products_batch_code` |
| `warehouses` | Fulfillment & reverse-logistics facilities | Unique `code` |
| `inventory` | Warehouse SKU stock levels & restock quantities | FK `products`, `warehouses` |

### 3. Customers & Orders (`orders.py`)
| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `customers` | Customer profiles, segment & CLV baseline | `ix_customers_external_ref`, `ix_customers_email`, `ix_customers_segment` |
| `orders` | Multi-channel orders with delivery duration & timestamps | `ix_orders_customer_date`, `ix_orders_channel_date`, `non_negative_order_total` |
| `order_items` | SKU line items inside orders | `ix_order_items_order_product`, `positive_order_item_qty` |

### 4. Return Management & Financial Resolutions (`returns.py`)
| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `return_reasons` | Standardized 14-reason taxonomy & domain owner | Unique `code`/`name`, `ix_return_reasons_category_group` |
| `return_requests` | 10-stage RMA lifecycle records | `ix_return_requests_status_req`, `ix_return_requests_customer_req`, `ix_return_requests_order_status` |
| `return_items` | Returned SKU quantities, recovery values & processing cost | `ix_return_items_product_reason`, `ix_return_items_request_product` |
| `refunds` | Net refund payout, restocking fees & reverse shipping deductions | `ix_refunds_request_status`, `ix_refunds_status_processed` |
| `replacements` | Replacement shipment records | `ix_replacements_return_request_id` |
| `exchanges` | Cross-SKU / variant exchange records | `ix_exchanges_return_request_id` |

### 5. Policies, Quality Control & Reverse Logistics (`operations.py`)
| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `return_policies` | Global, category, and product-scoped return rules | `ix_return_policies_scope`, `non_negative_window` |
| `policy_versions` | Historical policy configuration snapshots | Unique `(policy_id, version_number)` |
| `policy_violations` | Return policy exceptions & override records | `ix_policy_violations_return_request_id`, `ix_policy_violations_violation_type` |
| `product_inspections` | Warehouse QC condition grading, restock/repair/disposal outcomes | `ix_inspections_grade_decision`, `ix_product_inspections_return_request_id` |
| `product_defects` | Manufacturing, packaging & transit defects per batch/supplier | `ix_product_defects_sup_batch`, `ix_product_defects_defect_code` |
| `return_shipments` | Reverse pickup scheduling, couriers, transit hours & costs | `ix_return_shipments_courier_status`, `ix_return_shipments_return_request_id` |

### 6. Feedback, ML Intelligence & Automation (`intelligence.py`)
| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `customer_feedback` | Return feedback & offline NLP sentiment classification | `ix_feedback_sentiment_cat`, `ix_customer_feedback_product_id` |
| `product_reviews` | Customer product ratings & review corpus | `ix_product_reviews_product_id` |
| `ml_predictions` | Order/SKU return probability predictions, CI bands & top drivers | `ix_ml_predictions_entity`, `ix_ml_predictions_risk_category` |
| `forecasting_results` | Historical & horizon return volume forecasts with bounds | `ix_forecast_scope_date`, `ix_forecasting_results_forecast_date` |
| `anomaly_records` | Statistical & IsolationForest spike/batch anomalies | `ix_anomaly_status_sev`, `ix_anomaly_records_detected_at` |
| `risk_assessments` | Explainable non-punitive investigation risk scores | `ix_risk_assessments_tier_status`, `ix_risk_assessments_subject_id` |
| `recommendations` | Evidence-backed operational action items & priority tracking | `ix_recommendations_priority_status`, `ix_recommendations_category` |
| `notifications` | Real-time operational alerts across 9 rule types | `ix_notifications_user_read`, `ix_notifications_alert_type_read`, `ix_notifications_severity_created` |
| `workflow_executions` | Scheduled/manual automation execution audit logs | `ix_workflow_executions_workflow_name` |
