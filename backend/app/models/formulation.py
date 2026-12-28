"""Formulation project, candidate, run, lab-batch, and ML model ORM models."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType


def utc_now() -> datetime:
    return datetime.now(UTC)


class FormulationProject(Base):
    """User formulation design brief and target constraints."""

    __tablename__ = "formulation_projects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("workspaces.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_skin_hair_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    target_claims: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    texture_target: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ph_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    ph_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_cap_per_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    region: Mapped[str] = mapped_column(String(40), default="EU", nullable=False)
    flags_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ProjectIngredientCandidate(Base):
    """Candidate ingredient option for a specific functional role in a project."""

    __tablename__ = "project_ingredient_candidates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("formulation_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("ingredients.id"), nullable=False)
    functional_role: Mapped[str] = mapped_column(String(64), nullable=False)
    supplier_grade: Mapped[str | None] = mapped_column(String(120), nullable=True)
    min_pct: Mapped[float] = mapped_column(Float, nullable=False)
    max_pct: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    phase_hint: Mapped[str | None] = mapped_column(String(16), nullable=True)


class FormulationRun(Base):
    """Execution record for a deterministic or Bayesian optimization search."""

    __tablename__ = "formulation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("formulation_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_type: Mapped[str] = mapped_column(String(32), default="science_search", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    constraints_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FormulationCandidate(Base):
    """Evaluated formulation output with equations, safety, and uncertainty."""

    __tablename__ = "formulation_candidates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("formulation_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    formula_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    predicted_props_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    equations_latex_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    safety_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    regulatory_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    cost_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_pareto_optimal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cold_start_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    extrapolation_warning: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class LabBatch(Base):
    """Real measured lab/OEM batch result for surrogate model training."""

    __tablename__ = "lab_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("workspaces.id"), nullable=True)
    formulation_candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("formulation_candidates.id"), nullable=True
    )
    batch_size_g: Mapped[float] = mapped_column(Float, nullable=False)
    measured_ph: Mapped[float | None] = mapped_column(Float, nullable=True)
    measured_viscosity_cp: Mapped[float | None] = mapped_column(Float, nullable=True)
    shear_rate_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    stability_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    panel_scores_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    logged_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MLModelArtifact(Base):
    """Trained surrogate model metadata and cross-validated error metrics."""

    __tablename__ = "ml_models"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("workspaces.id"), nullable=True)
    target_property: Mapped[str] = mapped_column(String(80), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    training_sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    cv_rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_r2: Mapped[float | None] = mapped_column(Float, nullable=True)
    feature_names_json: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    artifact_path: Mapped[str] = mapped_column(Text, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
