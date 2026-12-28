"""Deterministic mass balance, batch scaling, and INCI declaration order."""

from dataclasses import dataclass

from app.models.enums import UNKNOWN_VALUE


@dataclass
class IngredientSpec:
    """Input ingredient specification for deterministic evaluation."""

    inci_name: str
    functional_role: str
    pct_ww: float
    phase: str = "A"
    cost_per_kg: float | None = None
    cas_number: str | None = None
    molecular_formula: str | None = None
    smiles: str | None = None
    pubchem_cid: int | None = None
    properties: dict[str, float | str] | None = None
    regulatory_rules: list[dict] | None = None


@dataclass
class MassBalanceResult:
    """Result of enforcing 100% w/w mass balance."""

    valid: bool
    total_pct: float
    water_qs_pct: float
    items_per_100g: list[dict]
    items_per_batch: list[dict]
    inci_declaration: list[str]
    equations_latex: list[str]
    errors: list[str]


def compute_mass_balance(
    ingredients: list[IngredientSpec],
    batch_size_g: float = 1000.0,
    auto_water_qs: bool = True,
) -> MassBalanceResult:
    """Enforce sum(% w/w) = 100.0%, optionally adjusting Aqua (Water) q.s."""
    errors: list[str] = []
    non_water = [i for i in ingredients if i.inci_name.strip().lower() not in {"aqua", "water", "aqua (water)"}]
    water_items = [i for i in ingredients if i.inci_name.strip().lower() in {"aqua", "water", "aqua (water)"}]

    non_water_sum = sum(i.pct_ww for i in non_water)
    if any(i.pct_ww < 0 for i in ingredients):
        errors.append("Negative % w/w concentration is invalid.")

    if auto_water_qs:
        water_qs = round(100.0 - non_water_sum, 6)
        if water_qs < 0:
            errors.append(f"Non-water ingredients sum to {non_water_sum:.4f}% (> 100%).")
        adjusted = list(non_water)
        if water_qs > 0:
            water_cost = water_items[0].cost_per_kg if water_items else 0.05
            adjusted.append(
                IngredientSpec(
                    inci_name=water_items[0].inci_name if water_items else "Aqua",
                    functional_role="solvent",
                    pct_ww=water_qs,
                    phase="A",
                    cost_per_kg=water_cost,
                    cas_number="7732-18-5",
                    molecular_formula="H2O",
                    smiles="O",
                    pubchem_cid=962,
                )
            )
    else:
        adjusted = list(ingredients)
        water_qs = sum(i.pct_ww for i in water_items)
        total = sum(i.pct_ww for i in adjusted)
        if abs(total - 100.0) > 1e-3:
            errors.append(f"Total % w/w is {total:.4f}%, must equal 100.0%.")

    total_pct = round(sum(i.pct_ww for i in adjusted), 6)
    sorted_desc = sorted(adjusted, key=lambda x: x.pct_ww, reverse=True)

    items_100g = [
        {
            "inci_name": i.inci_name,
            "functional_role": i.functional_role,
            "phase": i.phase,
            "pct_ww": round(i.pct_ww, 4),
            "grams_per_100g": round(i.pct_ww, 4),
            "cas_number": i.cas_number or UNKNOWN_VALUE,
            "molecular_formula": i.molecular_formula or UNKNOWN_VALUE,
            "smiles": i.smiles or UNKNOWN_VALUE,
            "pubchem_cid": i.pubchem_cid,
        }
        for i in sorted_desc
    ]
    items_batch = [
        {
            "inci_name": i.inci_name,
            "functional_role": i.functional_role,
            "phase": i.phase,
            "pct_ww": round(i.pct_ww, 4),
            "grams_per_batch": round((i.pct_ww / 100.0) * batch_size_g, 4),
            "cas_number": i.cas_number or UNKNOWN_VALUE,
            "molecular_formula": i.molecular_formula or UNKNOWN_VALUE,
            "smiles": i.smiles or UNKNOWN_VALUE,
            "pubchem_cid": i.pubchem_cid,
        }
        for i in sorted_desc
    ]

    # INCI declaration: descending order (>1% strictly ordered; <=1% may be listed in any order)
    inci_list = [i.inci_name for i in sorted_desc]

    eqs = [
        rf"w_{{\text{{water}}}} = 100 - \sum_{{i \neq \text{{water}}}} w_i = 100 - {non_water_sum:.2f} = {water_qs:.2f}\%\text{{ w/w}}",
        rf"m_{{i,\text{{batch}}}} = \frac{{w_i}}{{100}} \times {batch_size_g:.1f}\text{{ g}}",
    ]
    if not auto_water_qs:
        eqs[0] = rf"\sum_i w_i = {total_pct:.2f}\%\text{{ w/w}}"

    return MassBalanceResult(
        valid=len(errors) == 0 and abs(total_pct - 100.0) <= 1e-3,
        total_pct=total_pct,
        water_qs_pct=water_qs,
        items_per_100g=items_100g,
        items_per_batch=items_batch,
        inci_declaration=inci_list if len(errors) == 0 else [UNKNOWN_VALUE],
        equations_latex=eqs,
        errors=errors,
    )
