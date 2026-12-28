"""Cost model and manufacturing process guidance (phases A/B/C, temperatures, mixing)."""

from dataclasses import dataclass

from app.models.enums import UNKNOWN_VALUE
from app.science.mass_balance import IngredientSpec


@dataclass
class CostProcessResult:
    """Cost breakdown and phase-ordered manufacturing instructions."""

    cost_per_100g: float | str
    cost_per_batch: float | str
    cost_breakdown: list[dict]
    within_cost_cap: bool | None
    process_steps: list[dict]
    equations_latex: list[str]


def evaluate_cost_and_process(
    ingredients: list[IngredientSpec],
    batch_size_g: float = 1000.0,
    cost_cap_per_kg: float | None = None,
    is_emulsion: bool = True,
) -> CostProcessResult:
    """Calculate formulation cost and generate phase A/B/C addition & homogenization guidance."""
    breakdown: list[dict] = []
    known_cost_sum_100g = 0.0
    missing_cost = False

    for ing in ingredients:
        if ing.cost_per_kg is None:
            missing_cost = True
            breakdown.append(
                {
                    "inci_name": ing.inci_name,
                    "pct_ww": round(ing.pct_ww, 4),
                    "cost_per_100g": UNKNOWN_VALUE,
                }
            )
        else:
            # 100 g = 0.1 kg
            c_100g = (ing.pct_ww / 100.0) * 0.1 * ing.cost_per_kg
            known_cost_sum_100g += c_100g
            breakdown.append(
                {
                    "inci_name": ing.inci_name,
                    "pct_ww": round(ing.pct_ww, 4),
                    "cost_per_100g": round(c_100g, 4),
                }
            )

    if missing_cost and known_cost_sum_100g == 0:
        cost_100g: float | str = UNKNOWN_VALUE
        cost_batch: float | str = UNKNOWN_VALUE
        within_cap: bool | None = None
        eqs: list[str] = []
    else:
        cost_100g = round(known_cost_sum_100g, 4)
        cost_batch = round(known_cost_sum_100g * (batch_size_g / 100.0), 4)
        cost_per_kg_est = cost_100g * 10.0
        within_cap = (cost_per_kg_est <= cost_cap_per_kg) if cost_cap_per_kg is not None else None
        eqs = [
            rf"C_{{100\text{{g}}}} = \sum_i \frac{{w_i}}{{100}} \cdot 0.1 \cdot C_{{i,\text{{kg}}}} = {cost_100g:.4f}"
        ]

    # Phase grouping
    phase_a = [i.inci_name for i in ingredients if i.phase.upper() == "A"]
    phase_b = [i.inci_name for i in ingredients if i.phase.upper() == "B"]
    phase_c = [i.inci_name for i in ingredients if i.phase.upper() == "C"]

    if is_emulsion and phase_b:
        steps = [
            {
                "phase": "A",
                "ingredients": phase_a,
                "temperature_c": "70-75",
                "guidance": "Disperse water-soluble thickeners/humectants in Aqua; heat to 70-75 C with propeller mixing (300-500 rpm).",
            },
            {
                "phase": "B",
                "ingredients": phase_b,
                "temperature_c": "70-75",
                "guidance": "Melt oil-phase emollients and emulsifiers together at 70-75 C until uniform and clear.",
            },
            {
                "phase": "A+B",
                "ingredients": ["Phase B into Phase A"],
                "temperature_c": "70-75",
                "guidance": "Add Phase B slowly to Phase A under rotor-stator homogenization (3,000-5,000 rpm for 3-5 min), then cool under sweep agitation.",
            },
            {
                "phase": "C",
                "ingredients": phase_c or ["(No Phase C actives)"],
                "temperature_c": "< 40",
                "guidance": "Below 40 C, add heat-sensitive actives, preservatives, chelators, fragrance, and adjust pH.",
            },
        ]
    else:
        steps = [
            {
                "phase": "A",
                "ingredients": phase_a + phase_b,
                "temperature_c": "20-25",
                "guidance": "Hydrate polymers/humectants in main solvent at ambient temperature (300-600 rpm) until lump-free.",
            },
            {
                "phase": "C",
                "ingredients": phase_c or ["(No Phase C actives)"],
                "temperature_c": "20-25",
                "guidance": "Add actives, preservatives, and pH adjuster sequentially; mix gently to avoid aeration.",
            },
        ]

    return CostProcessResult(
        cost_per_100g=cost_100g,
        cost_per_batch=cost_batch,
        cost_breakdown=breakdown,
        within_cost_cap=within_cap,
        process_steps=steps,
        equations_latex=eqs,
    )
