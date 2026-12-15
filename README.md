# DECYNERA AI

**Decision Intelligence as a Service. Your Software. Now It Thinks Ahead.**

A multi-tenant, API-first platform that turns business data into explainable, prioritized
recommendations with human approval and outcome feedback. Final Year Project, team of 3,
4-month MVP.

## Repository layout

```
backend/        FastAPI + SQLAlchemy + PostgreSQL (Member 1)
  app/api/          routers (only /api/health is live in Week 1)
  app/core/         settings, logging
  app/database/     engine, session, Base, init_db
  app/models/       tenants, users, api_keys, business_records, customers,
                    recommendations, decisions, feedback
  app/schemas/      Pydantic request/response models
  app/services/     business logic (tenant-scoped)
  app/ai_engine/    modules/, evidence/, decision_engine/
frontend/       React + Vite + TypeScript + Tailwind (Member 3)
  src/components/   Sidebar, TopBar, KpiCard, ChartCard
  src/pages/        one page per module + Decisions + Data Upload
  src/layouts/      AppLayout (sidebar + top bar)
  src/services/     API client
  src/hooks/        useHealth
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
- Tables are created on backend start by `python -m app.database.init_db`.

## Quick start (without Docker for the apps)

```bash
docker compose up -d db redis

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python -m app.database.init_db
uvicorn app.main:app --reload
pytest

# Frontend (new terminal)
cd frontend
npm install
npm run dev        # proxies /api to http://localhost:8000
```

## Week 1 status

| Area | Done |
|---|---|
| Backend | FastAPI app, CORS, settings from env, `GET /api/health` with DB check, 8 SQLAlchemy models, tests |
| Database | Every table except `tenants` carries `tenant_id` (a test enforces this) |
| Frontend | Sidebar with all six modules, top bar with live API/DB status and mock-mode badge, KPI and chart placeholders |
| ML | `inspect_dataset.py` for the Kaggle CSV, first `compute_rfm()` |
| Contract | `docs/openapi.yaml` (OpenAPI 3.1, validated) |

### Design decisions to confirm as a team

1. `decisions` and `feedback` also carry `tenant_id` (the spec lists it only on the
   other tables). It makes tenant filtering a simple `WHERE tenant_id = ?` everywhere.
2. `customers` has a surrogate `id` plus the source `customer_id`, unique per tenant, because
   two tenants can share the same customer ID.
3. Added an `api_keys` table (hashed keys) for workflow step 4, plus `module`, `evidence`,
   `target_customer_id` and `is_simulated` on `recommendations`.
4. The tenant always comes from the JWT or API key, never from the request body.
5. Tables are created with `create_all` for Week 1. Move to Alembic migrations in Week 2.

Open the contract in https://editor.swagger.io (File > Import) to review it.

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
