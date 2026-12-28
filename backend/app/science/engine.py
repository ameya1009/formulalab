"""Unified deterministic Science Engine orchestrator."""

from dataclasses import asdict, dataclass

from app.science.compatibility import CompatibilityResult, evaluate_compatibility
from app.science.cost_and_process import CostProcessResult, evaluate_cost_and_process
from app.science.emulsion import EmulsionResult, evaluate_emulsion
from app.science.mass_balance import IngredientSpec, MassBalanceResult, compute_mass_balance
from app.science.rheology import RheologyResult, evaluate_rheology_and_texture
from app.science.safety_regulatory import SafetyRegulatoryResult, evaluate_safety_and_regulatory
from app.science.solubility import SolubilityResult, evaluate_solubility_and_partitioning
from app.science.stability import StabilityResult, evaluate_stability


@dataclass
class ScienceEvaluation:
    """Complete deterministic evaluation of a single candidate formulation."""

    feasible: bool
    overall_score: float
    mass_balance: MassBalanceResult
    emulsion: EmulsionResult
    compatibility: CompatibilityResult
    solubility: SolubilityResult
    rheology: RheologyResult
    stability: StabilityResult
    safety_regulatory: SafetyRegulatoryResult
    cost_process: CostProcessResult
    all_equations_latex: list[str]
    pros: list[str]
    cons: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_formulation(
    ingredients: list[IngredientSpec],
    region: str = "EU",
    batch_size_g: float = 1000.0,
    target_ph_min: float | None = None,
    target_ph_max: float | None = None,
    cost_cap_per_kg: float | None = None,
    is_leave_on: bool = True,
    auto_water_qs: bool = True,
) -> ScienceEvaluation:
    """Run all deterministic physical/chemical/regulatory checks before any ML."""
    mb = compute_mass_balance(ingredients, batch_size_g=batch_size_g, auto_water_qs=auto_water_qs)
    em = evaluate_emulsion(ingredients)
    comp = evaluate_compatibility(ingredients, target_ph_min=target_ph_min, target_ph_max=target_ph_max)
    sol = evaluate_solubility_and_partitioning(ingredients)
    rheo = evaluate_rheology_and_texture(ingredients)
    stab = evaluate_stability(ingredients)
    safe = evaluate_safety_and_regulatory(ingredients, region=region, is_leave_on=is_leave_on)
    cost = evaluate_cost_and_process(
        ingredients, batch_size_g=batch_size_g, cost_cap_per_kg=cost_cap_per_kg, is_emulsion=em.is_emulsion
    )

    critical_issues = [i for i in comp.issues if i.severity == "critical"]
    feasible = mb.valid and safe.compliant and len(critical_issues) == 0 and (cost.within_cost_cap is not False)

    # Transparent deterministic scoring (0-100)
    score = 50.0
    if feasible:
        score += 20.0
    if isinstance(em.hlb_match_score, (int, float)):
        score += 0.2 * float(em.hlb_match_score)
    if not comp.issues:
        score += 10.0
    else:
        score -= min(25.0, 10.0 * len(critical_issues) + 3.0 * (len(comp.issues) - len(critical_issues)))
    score = round(max(0.0, min(100.0, score)), 1)

    pros: list[str] = []
    cons: list[str] = []
    if mb.valid:
        pros.append(f"Mass balance verified at {mb.total_pct:.2f}% w/w (Water q.s. {mb.water_qs_pct:.2f}%).")
    else:
        cons.extend(mb.errors)
    if isinstance(em.hlb_match_score, (int, float)) and em.hlb_match_score >= 80:
        pros.append(f"Strong HLB match ({em.hlb_match_score}/100): blended {em.blended_hlb} vs required {em.required_hlb}.")
    elif isinstance(em.hlb_match_score, (int, float)) and em.hlb_match_score < 60:
        cons.append(f"Suboptimal HLB match ({em.hlb_match_score}/100): blended {em.blended_hlb} vs required {em.required_hlb}.")
    if safe.compliant:
        pros.append(f"Compliant with {region} concentration and ban rules.")
    else:
        cons.extend(safe.violations)
    for issue in comp.issues:
        if issue.severity in ("critical", "warning"):
            cons.append(issue.message)

    all_eqs = (
        mb.equations_latex
        + em.equations_latex
        + sol.equations_latex
        + rheo.equations_latex
        + stab.equations_latex
        + safe.equations_latex
        + cost.equations_latex
    )

    return ScienceEvaluation(
        feasible=feasible,
        overall_score=score,
        mass_balance=mb,
        emulsion=em,
        compatibility=comp,
        solubility=sol,
        rheology=rheo,
        stability=stab,
        safety_regulatory=safe,
        cost_process=cost,
        all_equations_latex=all_eqs,
        pros=pros,
        cons=cons,
    )
