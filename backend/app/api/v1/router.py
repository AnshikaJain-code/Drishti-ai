from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.evidence import router as evidence_router
from app.api.v1.endpoints.extraction import router as extraction_router
from app.api.v1.endpoints.protocols import router as protocols_router
from app.api.v1.endpoints.tasks import router as tasks_router
from app.api.v1.endpoints.users import router as users_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(evidence_router)
api_router.include_router(extraction_router)
api_router.include_router(protocols_router)
api_router.include_router(tasks_router)
api_router.include_router(users_router)
