"""Multi-objective Bayesian optimization (Optuna) and Pareto front extraction."""

from dataclasses import dataclass

import optuna

from app.science.engine import evaluate_formulation
from app.science.mass_balance import IngredientSpec
from app.science.search import RoleCandidateOption

optuna.logging.set_verbosity(optuna.logging.WARNING)


@dataclass
class OptimizationProposal:
    """Proposed formulation and its multi-objective metrics."""

    trial_number: int
    ingredients: list[dict]
    science_score: float
    cost_per_100g: float
    feasible: bool
    is_pareto_optimal: bool


def run_multi_objective_bo(
    candidates_by_role: dict[str, list[RoleCandidateOption]],
    region: str = "EU",
    n_trials: int = 25,
    target_ph_min: float | None = None,
    target_ph_max: float | None = None,
) -> list[OptimizationProposal]:
    """Use Optuna TPE multi-objective sampler to maximize science_score and minimize cost."""
    roles = [r for r, opts in candidates_by_role.items() if opts]
    if not roles:
        return []

    proposals: list[OptimizationProposal] = []

    def objective(trial: optuna.Trial) -> tuple[float, float]:
        specs: list[IngredientSpec] = []
        for role in roles:
            opts = candidates_by_role[role]
            idx = trial.suggest_int(f"{role}_opt", 0, len(opts) - 1)
            opt = opts[idx]
            pct = trial.suggest_float(f"{role}_pct", opt.min_pct, opt.max_pct)
            specs.append(
                IngredientSpec(
                    inci_name=opt.inci_name,
                    functional_role=opt.functional_role,
                    pct_ww=round(pct, 3),
                    phase=opt.phase,
                    cost_per_kg=opt.cost_per_kg,
                    cas_number=opt.cas_number,
                    molecular_formula=opt.molecular_formula,
                    smiles=opt.smiles,
                    pubchem_cid=opt.pubchem_cid,
                    properties=opt.properties,
                    regulatory_rules=opt.regulatory_rules,
                )
            )

        ev = evaluate_formulation(
            specs,
            region=region,
            target_ph_min=target_ph_min,
            target_ph_max=target_ph_max,
        )
        cost_val = (
            float(ev.cost_process.cost_per_100g)
            if isinstance(ev.cost_process.cost_per_100g, (int, float))
            else 999.0
        )
        score_val = ev.overall_score if ev.feasible else ev.overall_score * 0.25
        proposals.append(
            OptimizationProposal(
                trial_number=trial.number,
                ingredients=[
                    {"inci_name": s.inci_name, "role": s.functional_role, "pct_ww": s.pct_ww}
                    for s in specs
                ],
                science_score=ev.overall_score,
                cost_per_100g=cost_val,
                feasible=ev.feasible,
                is_pareto_optimal=False,
            )
        )
        return score_val, cost_val

    study = optuna.create_study(directions=["maximize", "minimize"])
    study.optimize(objective, n_trials=n_trials)

    pareto_nums = {t.number for t in study.best_trials}
    for prop in proposals:
        prop.is_pareto_optimal = prop.trial_number in pareto_nums

    proposals.sort(key=lambda p: (p.is_pareto_optimal, p.feasible, p.science_score), reverse=True)
    return proposals
