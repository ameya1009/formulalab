"""FormulaLab FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.exports import router as exports_router
from app.api.routes.formulations import router as formulations_router
from app.api.routes.ingredients import router as ingredients_router
from app.api.routes.ml_and_batches import router as ml_router
from app.core.config import settings

settings.validate_production_secrets()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Cosmetic and personal-care formulation research platform. "
        + settings.research_disclaimer
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(ingredients_router, prefix="/api/v1")
app.include_router(formulations_router, prefix="/api/v1")
app.include_router(ml_router, prefix="/api/v1")
app.include_router(exports_router, prefix="/api/v1")


@app.get("/health", tags=["system"])
async def health_check() -> dict:
    """Service health and mandatory research disclaimer."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "disclaimer": settings.research_disclaimer,
    }


@app.get("/readyz", tags=["system"])
async def readiness_check() -> dict:
    """Production readiness metadata (zero secret leakage)."""
    return {
        "status": "ready",
        "service": settings.app_name,
        "app_env": settings.app_env,
        "cors_origins_count": len(settings.cors_origins),
        "auth_enforced_on_lab_batch_writes": True,
    }
