from fastapi import APIRouter

from app.api.routes import auth, customers, dashboard, data, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(data.router)
api_router.include_router(dashboard.router)
api_router.include_router(customers.router)
# Week 10+: recommendations, decisions, feedback (see docs/openapi.yaml).
