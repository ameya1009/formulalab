"""Solubility & miscibility: Hansen Solubility Parameters (HSP) and logP partitioning."""

import math
from dataclasses import dataclass, field

from app.models.enums import UNKNOWN_VALUE
from app.science.mass_balance import IngredientSpec


@dataclass
class PartitioningEstimate:
    """Oil/water phase partitioning for an ingredient with known logP."""

    inci_name: str
    logp: float | str
    oil_phase_fraction_pct: float | str
    aqueous_phase_fraction_pct: float | str


@dataclass
class SolubilityResult:
    """HSP distance checks and logP-based partitioning."""

    hsp_pairs: list[dict] = field(default_factory=list)
    partitioning: list[PartitioningEstimate] = field(default_factory=list)
    equations_latex: list[str] = field(default_factory=list)


def hansen_distance(
    d1: float, p1: float, h1: float, d2: float, p2: float, h2: float
) -> float:
    """Compute Hansen solubility distance Ra = sqrt(4*(dD)^2 + (dP)^2 + (dH)^2)."""
    return math.sqrt(4.0 * (d1 - d2) ** 2 + (p1 - p2) ** 2 + (h1 - h2) ** 2)


def evaluate_solubility_and_partitioning(ingredients: list[IngredientSpec]) -> SolubilityResult:
    """Evaluate logP oil/water partitioning and HSP miscibility where data exist."""
    oil_pct = sum(i.pct_ww for i in ingredients if i.functional_role in {"emollient", "oil", "wax"})
    phi_o = min(max(oil_pct / 100.0, 0.0), 0.999)

    partitioning: list[PartitioningEstimate] = []
    eqs: list[str] = []

    for ing in ingredients:
        props = ing.properties or {}
        logp = props.get("logp")
        if isinstance(logp, (int, float)):
            if phi_o <= 0:
                f_oil = 0.0
            else:
                kow = 10.0 ** float(logp)
                f_oil = (phi_o * kow) / (phi_o * kow + (1.0 - phi_o))
            partitioning.append(
                PartitioningEstimate(
                    inci_name=ing.inci_name,
                    logp=round(float(logp), 2),
                    oil_phase_fraction_pct=round(f_oil * 100.0, 1),
                    aqueous_phase_fraction_pct=round((1.0 - f_oil) * 100.0, 1),
                )
            )
        else:
            partitioning.append(
                PartitioningEstimate(
                    inci_name=ing.inci_name,
                    logp=UNKNOWN_VALUE,
                    oil_phase_fraction_pct=UNKNOWN_VALUE,
                    aqueous_phase_fraction_pct=UNKNOWN_VALUE,
                )
            )

    if phi_o > 0:
        eqs.append(
            r"f_{\text{oil}} = \frac{\phi_o \cdot 10^{\log P}}{\phi_o \cdot 10^{\log P} + (1 - \phi_o)}"
        )

    # Check HSP between actives and primary solvent/emollient when dD, dP, dH exist
    hsp_pairs: list[dict] = []
    hsp_items = [
        i for i in ingredients
        if i.properties
        and all(isinstance(i.properties.get(k), (int, float)) for k in ("hsp_d", "hsp_p", "hsp_h"))
    ]
    for idx_a in range(len(hsp_items)):
        for idx_b in range(idx_a + 1, len(hsp_items)):
            a = hsp_items[idx_a]
            b = hsp_items[idx_b]
            pa, pb = a.properties or {}, b.properties or {}
            ra = hansen_distance(
                float(pa["hsp_d"]), float(pa["hsp_p"]), float(pa["hsp_h"]),
                float(pb["hsp_d"]), float(pb["hsp_p"]), float(pb["hsp_h"]),
            )
            hsp_pairs.append(
                {
                    "ingredient_a": a.inci_name,
                    "ingredient_b": b.inci_name,
                    "ra_mpa05": round(ra, 2),
                    "miscibility_note": "Good affinity (Ra < 8)" if ra < 8.0 else "Moderate/Low affinity (Ra >= 8)",
                }
            )
    if hsp_pairs:
        eqs.append(
            r"R_a = \sqrt{4(\delta_{D1}-\delta_{D2})^2 + (\delta_{P1}-\delta_{P2})^2 + (\delta_{H1}-\delta_{H2})^2}"
        )

    return SolubilityResult(hsp_pairs=hsp_pairs, partitioning=partitioning, equations_latex=eqs)
