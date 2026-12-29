from fastapi import APIRouter
from app.api.v1.admin import router as admin_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.registrations import router as registrations_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(registrations_router)
api_router.include_router(admin_router)
api_router.include_router(integrations_router)
