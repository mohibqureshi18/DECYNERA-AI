# DECYNERA AI

**Decision Intelligence as a Service. Your Software. Now It Thinks Ahead.**

A multi-tenant, API-first platform that turns business data into explainable, prioritized
recommendations with human approval and outcome feedback. Final Year Project, team of 3,
4-month MVP.

## Repository layout

```
backend/        FastAPI + SQLAlchemy + PostgreSQL (Member 1)
  alembic/          database migrations
  app/api/          routers: health, auth, data (more from Week 6)
  app/pipeline/     Layer 2: extract, standardize, validate, features
  app/core/         settings, logging
  app/database/     engine, session, Base
  app/models/       tenants, users, api_keys, data_uploads, business_records,
                    customers, recommendations, decisions, feedback
  app/scripts/      seed_demo, generate_sample_data
  sample_data/      SYNTHETIC Kaggle-shaped orders file for demos and tests
  app/schemas/      Pydantic request/response models
  app/services/     business logic (tenant-scoped)
  app/ai_engine/    modules/, evidence/, decision_engine/
frontend/       React + Vite + TypeScript + Tailwind (Member 3)
  src/components/   Sidebar, TopBar, KpiCard, ChartCard, RequireAuth, UploadReportView
  src/pages/        Login, one page per module, Decisions, Data Upload
  src/layouts/      AppLayout (sidebar + top bar)
  src/services/     typed API client (JWT, error envelope)
  src/hooks/        useAuth, useHealth
ml/             dataset inspection, preprocessing, RFM, churn (Member 2)
rag/            document processing, embeddings, ChromaDB (Weeks 13-14)
docs/openapi.yaml   shared API contract (draft for team review)
docker-compose.yml  Postgres 16, Redis 7, backend, frontend
```

## Quick start (Docker)

```bash
cp .env.example .env
docker compose up --build
```

- API: http://localhost:8000 (Swagger UI at `/docs`, health at `/api/health`)
- Web app: http://localhost:5173
- Migrations run on backend start (`alembic upgrade head`).
- Create the demo tenant and users: `docker compose exec backend python -m app.scripts.seed_demo`

Demo accounts (password `Demo@12345`, change with `DEMO_PASSWORD`):

| Role | Email | Can |
|---|---|---|
| owner | owner@demo.decynera.ai | everything, including API keys |
| manager | manager@demo.decynera.ai | upload data, approve recommendations (Week 10) |
| member | member@demo.decynera.ai | view only |

Then sign in at http://localhost:5173 and upload `backend/sample_data/synthetic_orders_sample.csv`.

## Quick start (without Docker for the apps)

```bash
docker compose up -d db redis

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m app.scripts.seed_demo
uvicorn app.main:app --reload
pytest                      # SQLite in memory; set TEST_DATABASE_URL to test on Postgres

# Frontend (new terminal)
cd frontend
npm install
npm run dev        # proxies /api to http://localhost:8000
```

## Progress

### Weeks 1-2: foundation (done)
FastAPI app, health check, SQLAlchemy models with `tenant_id` everywhere, React shell with
sidebar and KPI placeholders, docker-compose, OpenAPI contract.

### Weeks 3-5: auth and data pipeline (done, v0.2.0)

| Area | What works |
|---|---|
| Migrations | Alembic replaces `create_all`. New schema change: `alembic revision --autogenerate -m "..."` |
| Auth | `POST /api/auth/login` (JWT), `GET /api/auth/me`, API keys for external apps (`X-API-Key`), roles owner / manager / member |
| Errors | One envelope for every error: `{"error": {"code", "message", "details"}}` |
| Pipeline | CSV, XLSX and JSON. Maps spec and Kaggle column names, normalizes dates, amounts ("Rs. 1,200"), IDs ("12.0"), statuses ("canceled" to "cancelled") |
| Validation | Rejects rows with a missing or invalid date, missing total, negative values, or duplicates. Fills a missing total from price x quantity. The report lists counts per reason, empty and invalid values per column, and the first 25 rejected rows with their line numbers |
| Features | Per customer: recency, frequency, monetary, first/last order, tenure, average order value, items, categories, cancellation rate. Tenant-level revenue trend and category breakdown, ready for Week 6 |
| Frontend | Login page, protected routes, user and tenant in the top bar, drag-and-drop upload with the full validation report and upload history |
| Tests | 24 tests: auth, roles, API keys, upload formats, validation, features, tenant isolation. They pass on SQLite and PostgreSQL |

Performance: about 10 seconds per 100k rows, processed synchronously. The real dataset
(about 580k rows) takes roughly a minute; Celery moves this to the background in Week 8.

### Feature rules to confirm as a team
1. Recency is counted from the day after the latest order in the tenant's data, not from today,
   because the dataset is historical (2016-2018).
2. Cancelled and refunded orders count toward cancellation rate but not frequency or monetary.
3. Rows without a customer ID are kept for business KPIs but left out of customer features.
4. Each upload adds rows. Uploading the same file twice duplicates its orders (dedupe across
   uploads is a Week 6 decision).

### Schema decisions to confirm as a team
1. `decisions` and `feedback` also carry `tenant_id`, so tenant filtering is the same on every table.
2. `customers` has a surrogate `id` plus the source `customer_id`, unique per tenant.
3. Added `api_keys` (hashed) and `data_uploads` tables; `recommendations` has `module`,
   `evidence`, `target_customer_id` and `is_simulated`.
4. The tenant always comes from the JWT or API key, never from the request body.
5. User emails are unique across tenants, so login needs only email and password.

Open the contract in https://editor.swagger.io (File > Import) to review it, or use
http://localhost:8000/docs for the live endpoints.

## Mock mode

`MOCK_MODE=true` lets the demo run without the OpenAI API or a full dataset. Every analytics
response carries `is_simulated`, and the UI shows a "Mock mode · simulated data" badge, so
simulated results are never presented as real predictions.

## Modules

1. Business Intelligence
2. Customer Intelligence
3. Next Best Action
4. Campaign Optimization (prototype)
5. Content Strategy (prototype, RAG)
6. Adaptive Business Planning (prototype)
