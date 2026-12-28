"""Feasible combination search over candidate ingredients per functional role."""

import itertools
from dataclasses import dataclass

from app.science.engine import ScienceEvaluation, evaluate_formulation
from app.science.mass_balance import IngredientSpec


@dataclass
class RoleCandidateOption:
    """One candidate option with min/max % w/w range for a functional role."""

    inci_name: str
    functional_role: str
    min_pct: float
    max_pct: float
    phase: str = "A"
    cost_per_kg: float | None = None
    cas_number: str | None = None
    molecular_formula: str | None = None
    smiles: str | None = None
    pubchem_cid: int | None = None
    properties: dict[str, float | str] | None = None
    regulatory_rules: list[dict] | None = None


def search_formulations(
    candidates_by_role: dict[str, list[RoleCandidateOption]],
    region: str = "EU",
    batch_size_g: float = 1000.0,
    target_ph_min: float | None = None,
    target_ph_max: float | None = None,
    cost_cap_per_kg: float | None = None,
    max_combinations: int = 50,
    top_k: int = 10,
) -> list[ScienceEvaluation]:
    """Generate and rank feasible formulations across role options using midpoints & bounds."""
    roles = [r for r, opts in candidates_by_role.items() if opts]
    if not roles:
        return []

    option_lists = [candidates_by_role[r] for r in roles]
    results: list[ScienceEvaluation] = []

    for combo in itertools.islice(itertools.product(*option_lists), max_combinations):
        specs = [
            IngredientSpec(
                inci_name=opt.inci_name,
                functional_role=opt.functional_role,
                pct_ww=round((opt.min_pct + opt.max_pct) / 2.0, 3),
                phase=opt.phase,
                cost_per_kg=opt.cost_per_kg,
                cas_number=opt.cas_number,
                molecular_formula=opt.molecular_formula,
                smiles=opt.smiles,
                pubchem_cid=opt.pubchem_cid,
                properties=opt.properties,
                regulatory_rules=opt.regulatory_rules,
            )
            for opt in combo
        ]
        ev = evaluate_formulation(
            specs,
            region=region,
            batch_size_g=batch_size_g,
            target_ph_min=target_ph_min,
            target_ph_max=target_ph_max,
            cost_cap_per_kg=cost_cap_per_kg,
        )
        results.append(ev)

    results.sort(key=lambda r: (r.feasible, r.overall_score), reverse=True)
    return results[:top_k]
