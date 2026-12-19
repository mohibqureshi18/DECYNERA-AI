# DECYNERA AI

**Decision Intelligence as a Service. Your Software. Now It Thinks Ahead.**

A multi-tenant, API-first platform that turns business data into explainable, prioritized
recommendations with human approval and outcome feedback. Final Year Project, team of 3,
4-month MVP.

## Repository layout

```
backend/        FastAPI + SQLAlchemy + PostgreSQL (Member 1)
  alembic/          database migrations
  app/api/          routers: health, auth, data, dashboard, customers
  app/intelligence/ Module 1 (business.py), Module 2 (customers.py, churn.py)
  app/worker.py     Celery app and background tasks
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
docker-compose.yml  Postgres 16, Redis 7, backend, Celery worker, frontend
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
# second terminal: the worker that processes uploads
celery -A app.worker worker --loglevel=info --pool=solo   # --pool=solo is needed on Windows
# (or set CELERY_EAGER=true in backend/.env to skip the worker and process uploads inline)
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

### Weeks 6-9: Business Intelligence and Customer Intelligence (done, v0.3.0)

| Area | What works |
|---|---|
| Module 1 | `GET /api/dashboard/kpis`: revenue, orders, active customers, average order value, items, cancellation rate, change against the previous period, and rule-based risks (revenue drop, high cancellations, customer decline, category decline). `GET /api/dashboard/sales`: revenue trend by day, week or month, and breakdowns by category, payment method and order status |
| Module 2 | RFM scores (quintiles 1-5) and 11 named segments (Champions, Loyal, At Risk, Cannot Lose Them, ...), refreshed after every upload. `GET /api/customers` with segment, risk, search and sorting; `GET /api/customers/rfm` summary |
| Churn model | Label, training and evaluation described below. Logistic regression and random forest compared with a recency-rule baseline; the best F1 is saved as a versioned model (`model_runs` table) and scores every customer. Re-scored after each upload |
| Background jobs | Uploads run in a Celery worker with Redis. The API returns 202 and the page polls until the upload finishes |
| Mock mode | With no data and `MOCK_MODE=true`, the dashboard and RFM summary use a generated sample and show a "Simulated" banner (`is_simulated: true`) |
| Frontend | Dashboard with period selector, KPI cards with change, risk notices and four Recharts charts. Customer Intelligence page with segment chart, churn-risk histogram, churn alerts, model card with metrics and a Train/Retrain button, and a searchable customer table |
| Tests | 34 tests, passing on SQLite and PostgreSQL |

**Datasets (v0.3.2).** Every completed upload is a dataset. The *Dataset* menu in the top bar
chooses what Business Intelligence and Customer Intelligence are based on: one upload, or all
uploads combined (orders are added together, so overlapping files count twice; uploading the
exact same file twice shows a warning). Each page says which dataset it uses. In the API, pass
`upload_id` to `/api/dashboard/*`, `/api/customers*` and `POST /api/customers/churn/train`; leave
it out for all datasets. *Data Upload → Your datasets* has **Analyze** (switch to that dataset)
and **Delete** (owner or manager): `DELETE /api/data/uploads/{id}` removes the upload and its
order rows and recalculates customers, segments and churn scores from what remains (about 15 s
for 100k rows). Run `alembic upgrade head` after pulling: one new migration.

**Churn label (confirm with your supervisor).** There is no churn column in the data, so the
label is built from behaviour: take a cutoff date 90 days before the latest order; a customer
who bought before the cutoff is *churned* if they made no valid purchase in the 90 days after
it. Features come only from orders up to the cutoff, so the model never sees the future.
Scores then estimate the chance of no purchase in the next 90 days.

**Using the real Kaggle dataset.** No code changes are needed: sign in as owner or manager
and upload `Pakistan Largest Ecommerce Dataset.csv` (86 MB) on the Data Upload page, then press
*Train model* on the Customer Intelligence page. All 11 needed columns are recognised
(`increment_id`, `created_at`, `Customer ID`, `grand_total`, `qty_ordered`, `category_name_1`,
`status`, ...). Results on that file (19 Dec 2026):

| | |
|---|---|
| Rows loaded | 584,253 of 584,524 (195 duplicates, 76 negative totals rejected), about 70 s |
| Customers / orders | 115,326 customers, 408,753 orders, 1 Jul 2016 to 28 Aug 2018 |
| Revenue (excluding cancelled and refunded) | Rs 1.22 billion from 206,947 orders; 49% of orders cancelled or refunded |
| Churn label | 97% of the 76,752 customers who bought before 30 May 2018 did not buy again in the next 90 days |
| Churn model | Logistic regression, ROC AUC 0.82, balanced accuracy 0.74 (random forest 0.80 / 0.68; recency rule 0.68; "everyone churns" 0.50) |
| Strongest signals | Monetary, recency, average order value |

Two things the real file taught us, both handled in code:
1. `grand_total` is the **order** total repeated on every line of a multi-line order. The
   pipeline detects this and splits it across the lines by item value; otherwise revenue
   would be overstated by about 28%.
2. Because 97% of customers churn, F1 on the churn class is misleading ("everyone churns"
   scores 0.98). The model is therefore chosen by ROC AUC, and balanced accuracy and macro F1
   are reported next to F1. Quote those in the report.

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
