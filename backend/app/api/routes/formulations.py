"""API routes for deterministic formulation evaluation and combination search."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.config import settings
from app.science.engine import evaluate_formulation
from app.science.mass_balance import IngredientSpec
from app.science.search import RoleCandidateOption, search_formulations
from app.science.templates import recommend_formulation_plan

router = APIRouter(prefix="/formulations", tags=["formulations"])


class IngredientInput(BaseModel):
    inci_name: str
    functional_role: str
    pct_ww: float = Field(..., ge=0.0, le=100.0)
    phase: str = "A"
    cost_per_kg: float | None = None
    cas_number: str | None = None
    molecular_formula: str | None = None
    smiles: str | None = None
    pubchem_cid: int | None = None
    properties: dict[str, float | str] | None = None
    regulatory_rules: list[dict] | None = None


class EvaluateRequest(BaseModel):
    ingredients: list[IngredientInput]
    region: str = "EU"
    batch_size_g: float = 1000.0
    target_ph_min: float | None = None
    target_ph_max: float | None = None
    cost_cap_per_kg: float | None = None
    is_leave_on: bool = True
    auto_water_qs: bool = True


class CandidateOptionInput(BaseModel):
    inci_name: str
    functional_role: str
    min_pct: float = Field(..., ge=0.0, le=100.0)
    max_pct: float = Field(..., ge=0.0, le=100.0)
    phase: str = "A"
    cost_per_kg: float | None = None
    cas_number: str | None = None
    molecular_formula: str | None = None
    smiles: str | None = None
    pubchem_cid: int | None = None
    properties: dict[str, float | str] | None = None
    regulatory_rules: list[dict] | None = None


class SearchRequest(BaseModel):
    candidates_by_role: dict[str, list[CandidateOptionInput]]
    region: str = "EU"
    batch_size_g: float = 1000.0
    target_ph_min: float | None = None
    target_ph_max: float | None = None
    cost_cap_per_kg: float | None = None
    max_combinations: int = 50
    top_k: int = 10


@router.post("/evaluate")
async def evaluate_single(req: EvaluateRequest) -> dict:
    """Deterministically evaluate one formulation."""
    specs = [IngredientSpec(**item.model_dump()) for item in req.ingredients]
    ev = evaluate_formulation(
        specs,
        region=req.region,
        batch_size_g=req.batch_size_g,
        target_ph_min=req.target_ph_min,
        target_ph_max=req.target_ph_max,
        cost_cap_per_kg=req.cost_cap_per_kg,
        is_leave_on=req.is_leave_on,
        auto_water_qs=req.auto_water_qs,
    )
    return {
        "disclaimer": settings.research_disclaimer,
        "cold_start_mode": True,
        "evaluation": ev.to_dict(),
    }


class RecommendRequest(BaseModel):
    goal_text: str = Field(..., min_length=2)
    region: str = "EU"
    batch_size_g: float = 1000.0
    target_ph_min: float | None = None
    target_ph_max: float | None = None


@router.post("/recommend")
async def recommend_cream_or_product(req: RecommendRequest) -> dict:
    """Recommend materials, equipment, and step-by-step making instructions for a requested cream."""
    plan = recommend_formulation_plan(
        goal_text=req.goal_text,
        region=req.region,
        batch_size_g=req.batch_size_g,
        target_ph_min=req.target_ph_min,
        target_ph_max=req.target_ph_max,
    )
    return {
        "disclaimer": settings.research_disclaimer,
        "cold_start_mode": True,
        "template_name": plan.template_name,
        "rationale": plan.rationale,
        "equipment_needed": plan.equipment_needed,
        "candidates_by_role": plan.candidates_by_role,
        "detailed_steps": plan.detailed_steps,
        "evaluation": plan.evaluation.to_dict(),
    }


@router.post("/search")
async def search_combinations(req: SearchRequest) -> dict:
    """Search and rank feasible combinations across functional role options."""
    pool = {
        role: [RoleCandidateOption(**opt.model_dump()) for opt in opts]
        for role, opts in req.candidates_by_role.items()
    }
    ranked = search_formulations(
        pool,
        region=req.region,
        batch_size_g=req.batch_size_g,
        target_ph_min=req.target_ph_min,
        target_ph_max=req.target_ph_max,
        cost_cap_per_kg=req.cost_cap_per_kg,
        max_combinations=req.max_combinations,
        top_k=req.top_k,
    )
    return {
        "disclaimer": settings.research_disclaimer,
        "cold_start_mode": True,
        "count": len(ranked),
        "results": [r.to_dict() for r in ranked],
    }
