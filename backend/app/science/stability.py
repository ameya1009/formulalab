"""Stability engine: Arrhenius shelf-life estimation and temperature/freeze-thaw risk flags."""

import math
from dataclasses import dataclass, field

from app.models.enums import UNKNOWN_VALUE
from app.science.mass_balance import IngredientSpec

GAS_CONSTANT_R = 8.314462618  # J / (mol * K)


@dataclass
class StabilityResult:
    """Arrhenius-based shelf-life and environmental stress flags."""

    estimated_shelf_life_months: float | str
    limiting_active: str | None
    freeze_thaw_risk: str
    elevated_temp_risk: str
    arrhenius_curve: list[dict] = field(default_factory=list)
    equations_latex: list[str] = field(default_factory=list)


def evaluate_stability(
    ingredients: list[IngredientSpec],
    storage_temp_c: float = 25.0,
    accelerated_temp_c: float = 40.0,
    accelerated_t90_days: float = 90.0,
) -> StabilityResult:
    """Compute Arrhenius shelf-life from active activation energy Ea (J/mol) if available."""
    actives_with_ea = [
        (i, float(i.properties["activation_energy_j_mol"]))
        for i in ingredients
        if i.properties and isinstance(i.properties.get("activation_energy_j_mol"), (int, float))
    ]

    t_use_k = storage_temp_c + 273.15
    t_acc_k = accelerated_temp_c + 273.15

    eqs: list[str] = []
    if not actives_with_ea:
        shelf_life: float | str = UNKNOWN_VALUE
        limiting: str | None = None
        curve: list[dict] = []
    else:
        # Limiting active is the one with the lowest Ea or shortest predicted t90
        t90_days_list: list[tuple[str, float, float]] = []
        for ing, ea in actives_with_ea:
            t90_use = accelerated_t90_days * math.exp((ea / GAS_CONSTANT_R) * (1.0 / t_use_k - 1.0 / t_acc_k))
            t90_days_list.append((ing.inci_name, ea, t90_use))

        limiting, min_ea, min_t90_days = min(t90_days_list, key=lambda x: x[2])
        shelf_life = round(min_t90_days / 30.4375, 1)

        curve = []
        for temp_c in [4.0, 20.0, 25.0, 30.0, 40.0, 45.0]:
            tk = temp_c + 273.15
            days = accelerated_t90_days * math.exp((min_ea / GAS_CONSTANT_R) * (1.0 / tk - 1.0 / t_acc_k))
            curve.append({"temp_c": temp_c, "t90_months": round(days / 30.4375, 1)})

        eqs.append(
            rf"t_{{90}}(T_{{\text{{use}}}}) = t_{{90}}(T_{{\text{{acc}}}}) \exp\!\left(\frac{{E_a}}{{R}}\left(\frac{{1}}{{T_{{\text{{use}}}}}} - \frac{{1}}{{T_{{\text{{acc}}}}}}\right)\right) = {shelf_life:.1f}\text{{ months}}"
        )

    water_pct = sum(i.pct_ww for i in ingredients if i.inci_name.strip().lower() in {"aqua", "water"})
    has_glycols = any(
        any(g in i.inci_name.lower() for g in ("glycerin", "propylene glycol", "propanediol", "butylene glycol"))
        and i.pct_ww >= 2.0
        for i in ingredients
    )
    freeze_risk = (
        "Low (cryoprotectant polyol >= 2%)"
        if (water_pct > 20.0 and has_glycols)
        else ("Moderate/High (high free water without >=2% polyol)" if water_pct > 20.0 else "Low (anhydrous)")
    )
    elevated_risk = (
        "High (oxidation/thermal-sensitive active present)"
        if any(i.properties and i.properties.get("oxidation_risk") in (True, "high", "true") for i in ingredients)
        else "Low/Standard"
    )

    return StabilityResult(
        estimated_shelf_life_months=shelf_life,
        limiting_active=limiting,
        freeze_thaw_risk=freeze_risk,
        elevated_temp_risk=elevated_risk,
        arrhenius_curve=curve,
        equations_latex=eqs,
    )
