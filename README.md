# ReturnRadar

**ReturnRadar – AI-Powered Product Return Analytics and Return Intelligence Platform**

ReturnRadar is an enterprise product return management, reverse logistics, financial impact, root-cause intelligence, and explainable machine-learning platform built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL 16**, **Redis 7**, **Scikit-learn**, **XGBoost**, **Statsmodels**, **React 18**, **TypeScript**, **Tailwind CSS**, and **Recharts**.

## Workspace Modules (20 Commercial SaaS Pages)

| Domain | Pages |
|---|---|
| **Return Intelligence** | Overview Dashboard (`/`), Return Management (`/returns`), Return Analytics (`/return-analytics`), Product Intelligence (`/products`), Customer Intelligence (`/customers`), Supplier Analytics (`/suppliers`), Financial Analytics (`/financials`) |
| **ML & Root Cause AI** | Return Forecasting (`/forecasting`), Return Risk Prediction (`/risk-prediction`), Anomaly Detection (`/anomalies`), Root Cause Analysis (`/root-causes`), Recommendations (`/recommendations`) |
| **Operations & Governance** | Return Inspection & QC (`/inspections`), Return Logistics (`/logistics`), Customer Feedback & NLP (`/feedback`), Return Policy Management (`/policies`), Executive Reports (`/reports`), Notifications & Automation (`/notifications`) |
| **Administration** | User & Role Management (`/users`), Platform Settings & Backup Recovery (`/settings`) |

## Core Capabilities

- **10-Stage Return Lifecycle**: Full RMA state machine (`Requested` -> `Completed`), document uploads, policy evaluation/versioning, refunds, replacements, and exchanges.
- **Financial & Recovery Attribution**: Separates gross returned value, net refund disbursements, restocking fees, recoverable inventory value, reverse logistics shipping, processing overhead, and net economic impact.
- **Open-Source ML & Statistical Engine**: Benchmarks Logistic Regression, Random Forest, Gradient Boosting, and XGBoost on leak-free temporal features; runs Holt-Winters + seasonal Ridge forecasts, IsolationForest anomaly detection, advisory non-punitive risk scoring, offline TF-IDF/lexicon sentiment NLP, and 8-dimension Root Cause Analysis.
- **Enterprise Security & Automation**: Argon2id hashing, JWT rotation, 8 RBAC roles (14 permissions + PII masking), OWASP response headers, sliding-window rate limiting, background scheduled analytics cycles, CSV/Excel/PDF reporting, and SHA-256 verified JSON backups.

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema & 35-Table PostgreSQL ERD](docs/DATABASE.md)
- [ML, Forecasting, Anomaly & NLP Methodology](docs/ML_METHODOLOGY.md)
- [API Reference Guide (88 Paths)](docs/API_GUIDE.md)
- [Installation & Deployment Guide](docs/DEPLOYMENT.md)

## Quick Start

```bash
# 1. Start PostgreSQL 16 + Redis 7 + FastAPI + React via Docker Compose
docker compose up --build -d

# 2. Seed clearly labeled synthetic evaluation data (is_synthetic=true)
docker compose exec backend python -m app.seeds.run_seed --customers 160 --orders 750 --days 180
```

Synthetic demo credentials (`@returnradar.io`):
- **Admin**: `admin@returnradar.io` / `AdminPass#2026`
- **Analyst**: `analyst@returnradar.io` / `AnalystPass#2026`
- **Return Manager**: `manager@returnradar.io` / `ManagerPass#2026`
- **QC Inspector**: `inspector@returnradar.io` / `InspectPass#2026`
