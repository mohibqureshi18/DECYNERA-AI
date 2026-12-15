from fastapi import APIRouter

from app.api.routes import health

api_router = APIRouter()
api_router.include_router(health.router)
# Week 2+: auth, data, dashboard, customers, recommendations, decisions, feedback
# routers go here, following docs/openapi.yaml.
