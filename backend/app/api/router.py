from fastapi import APIRouter

from app.api.routes import auth, data, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(data.router)
# Week 6+: dashboard, customers, recommendations, decisions, feedback (see docs/openapi.yaml).
