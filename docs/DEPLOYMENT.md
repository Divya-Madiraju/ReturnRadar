# ReturnRadar Installation & Deployment Guide

## Prerequisites
- **Python**: 3.11+ (verified on 3.14.4)
- **Node.js**: 20+ (verified on 24.19.0)
- **PostgreSQL**: 16+
- **Redis**: 7+ (optional cache & rate-limit store; graceful in-memory fallback when absent)
- **Docker & Docker Compose**: optional containerized stack (`docker-compose.yml`)

## 1. Environment Configuration
Copy `.env.example` to `.env` and update secrets for non-local environments:
```bash
cp .env.example .env
```
Key variables:
- `DATABASE_URL`: PostgreSQL 16 connection URI (`postgresql+psycopg://returnradar:returnradar@127.0.0.1:5432/returnradar`)
- `TEST_DATABASE_URL`: Isolated test PostgreSQL DB (`.../returnradar_test`)
- `REDIS_URL`: Redis URI (`redis://127.0.0.1:6379/0`)
- `JWT_SECRET_KEY`: High-entropy 32+ byte secret key
- `RATE_LIMIT_PER_MINUTE`: Sliding-window request limit (`180` default)

## 2. Docker Compose Deployment (Recommended)
```bash
docker compose up --build -d
```
Services started cleanly by `docker-compose.yml`:
1. `postgres` (`postgres:16-alpine` on port `5432` with `pg_isready` health check)
2. `redis` (`redis:7-alpine` on port `6379` with AOF persistence)
3. `backend` (runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000`)
4. `frontend` (serves React/Vite frontend on port `5173`)

Seed synthetic demo data inside the running backend container:
```bash
docker compose exec backend python -m app.seeds.run_seed --customers 160 --orders 750 --days 180
```

## 3. Manual Local Setup

### Backend
```bash
cd backend
pip install -e ".[dev]"
alembic upgrade head
alembic check
python -m app.seeds.run_seed --customers 160 --orders 750 --days 180
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173` and sign in using synthetic evaluation accounts (`admin@returnradar.io` / `AdminPass#2026`).

## 4. Automated Test Verification
- **Backend (PostgreSQL 16)**:
  ```bash
  cd backend
  ruff check app tests
  RETURNRADAR_USE_POSTGRES=1 pytest -v --tb=short
  ```
- **Frontend (TypeScript + Vitest + Production Build)**:
  ```bash
  cd frontend
  npm run typecheck
  npm run test
  npm run build
  ```
- **Full-Stack Browser E2E (Playwright)**:
  ```bash
  cd frontend
  npm run test:e2e
  ```
