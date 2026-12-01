from fastapi import APIRouter

from lablint.api.v1.routes import health, runs, submissions, uploads

# Each feature adds one include_router line for its own routes.
router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(uploads.router)
router.include_router(submissions.router)
router.include_router(runs.router)
