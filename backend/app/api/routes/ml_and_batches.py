"""Lab batch logging, surrogate retraining metrics, and Bayesian optimization endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import get_current_user, require_workspace_member
from app.api.routes.formulations import CandidateOptionInput
from app.core.config import settings
from app.core.database import get_db
from app.ml.optimizer import run_multi_objective_bo
from app.models.auth import User
from app.models.formulation import LabBatch, MLModelArtifact
from app.science.search import RoleCandidateOption

router = APIRouter(prefix="/ml", tags=["ml-and-batches"])


class LabBatchCreate(BaseModel):
    workspace_id: uuid.UUID | None = None
    formulation_candidate_id: uuid.UUID | None = None
    batch_size_g: float = Field(..., gt=0)
    measured_ph: float | None = None
    measured_viscosity_cp: float | None = None
    shear_rate_s: float | None = None
    stability_notes: str | None = None
    panel_scores: dict[str, float] = Field(default_factory=dict)


class BORequest(BaseModel):
    candidates_by_role: dict[str, list[CandidateOptionInput]]
    region: str = "EU"
    n_trials: int = Field(default=25, ge=5, le=200)
    target_ph_min: float | None = None
    target_ph_max: float | None = None


@router.post("/lab-batches", status_code=201)
async def log_lab_batch(
    payload: LabBatchCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Log real measured lab/OEM batch results (authenticated + tenant-scoped)."""
    if payload.workspace_id is not None:
        await require_workspace_member(payload.workspace_id, current_user, db)
    batch = LabBatch(
        workspace_id=payload.workspace_id,
        formulation_candidate_id=payload.formulation_candidate_id,
        batch_size_g=payload.batch_size_g,
        measured_ph=payload.measured_ph,
        measured_viscosity_cp=payload.measured_viscosity_cp,
        shear_rate_s=payload.shear_rate_s,
        stability_notes=payload.stability_notes,
        panel_scores_json=payload.panel_scores,
        logged_by=current_user.id,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)
    return {"id": str(batch.id), "logged_at": batch.logged_at.isoformat()}


@router.get("/models/metrics")
async def list_model_metrics(db: AsyncSession = Depends(get_db)) -> dict:
    """Return cross-validated model performance metrics over time."""
    try:
        res = await db.execute(select(MLModelArtifact).order_by(MLModelArtifact.trained_at.desc()))
        models = res.scalars().all()
    except (SQLAlchemyError, OSError):
        return {
            "cold_start_mode": True,
            "message": "Cold-start mode (database offline; relying on deterministic Science Engine).",
            "models": [],
        }
    if not models:
        return {
            "cold_start_mode": True,
            "message": "No trained surrogate models yet; relying on deterministic Science Engine.",
            "models": [],
        }
    return {
        "cold_start_mode": False,
        "models": [
            {
                "id": str(m.id),
                "target_property": m.target_property,
                "model_type": m.model_type,
                "training_sample_count": m.training_sample_count,
                "cv_rmse": m.cv_rmse,
                "cv_mae": m.cv_mae,
                "cv_r2": m.cv_r2,
                "trained_at": m.trained_at.isoformat(),
            }
            for m in models
        ],
    }


@router.post("/optimize")
async def run_bayesian_optimization(req: BORequest) -> dict:
    """Run multi-objective Bayesian optimization and return Pareto front proposals."""
    try:
        pool = {
            role: [RoleCandidateOption(**opt.model_dump()) for opt in opts]
            for role, opts in req.candidates_by_role.items()
        }
    except TypeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    proposals = run_multi_objective_bo(
        pool,
        region=req.region,
        n_trials=req.n_trials,
        target_ph_min=req.target_ph_min,
        target_ph_max=req.target_ph_max,
    )
    return {
        "disclaimer": settings.research_disclaimer,
        "total_trials": len(proposals),
        "pareto_count": sum(1 for p in proposals if p.is_pareto_optimal),
        "proposals": [p.__dict__ for p in proposals],
    }
