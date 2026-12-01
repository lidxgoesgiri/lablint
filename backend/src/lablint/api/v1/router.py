from fastapi import APIRouter

from lablint.api.v1.routes import health

# Each feature adds one include_router line for its own routes.
router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
