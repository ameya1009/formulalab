"""Safety & regulatory engine: regional limits, EU 26 allergens, comedogenicity, and MoS."""

from dataclasses import dataclass, field

from app.models.enums import UNKNOWN_VALUE
from app.science.mass_balance import IngredientSpec

# EU Cosmetics Regulation (EC) No 1223/2009 Annex III classic 26 fragrance allergens
EU_26_FRAGRANCE_ALLERGENS = {
    "amyl cinnamal",
    "benzyl alcohol",
    "cinnamyl alcohol",
    "citral",
    "eugenol",
    "hydroxycitronellal",
    "isoeugenol",
    "amylcinnamyl alcohol",
    "benzyl salicylate",
    "cinnamal",
    "coumarin",
    "geraniol",
    "hydroxyisohexyl 3-cyclohexene carboxaldehyde",
    "anise alcohol",
    "benzyl cinnamate",
    "farnesol",
    "butylphenyl methylpropional",
    "linalool",
    "benzyl benzoate",
    "citronellol",
    "hexyl cinnamal",
    "limonene",
    "methyl 2-octynoate",
    "alpha-isomethyl ionone",
    "evernia prunastri extract",
    "evernia furfuracea extract",
}


@dataclass
class SafetyRegulatoryResult:
    """Regional compliance, allergen flags, risk profile, and Margin of Safety."""

    compliant: bool
    region: str
    violations: list[str] = field(default_factory=list)
    allergen_declarations: list[str] = field(default_factory=list)
    contraindications: list[str] = field(default_factory=list)
    comedogenicity_max: int | str = UNKNOWN_VALUE
    irritation_risk: str = UNKNOWN_VALUE
    margin_of_safety: dict[str, float | str] = field(default_factory=dict)
    equations_latex: list[str] = field(default_factory=list)


def evaluate_safety_and_regulatory(
    ingredients: list[IngredientSpec],
    region: str = "EU",
    is_leave_on: bool = True,
    daily_applied_amount_g: float = 1.54,  # SCCS Notes of Guidance default face cream (1.54 g/day)
    body_weight_kg: float = 60.0,
) -> SafetyRegulatoryResult:
    """Check regional concentration limits, EU 26 allergens, contraindications, and MoS."""
    violations: list[str] = []
    allergens: list[str] = []
    contraindications: list[str] = []
    comedo_scores: list[int] = []
    irrit_scores: list[float] = []
    mos_map: dict[str, float | str] = {}
    eqs: list[str] = []

    allergen_threshold = 0.001 if is_leave_on else 0.01

    for ing in ingredients:
        inci_lower = ing.inci_name.strip().lower()
        props = ing.properties or {}

        # EU 26 allergen declaration check
        if inci_lower in EU_26_FRAGRANCE_ALLERGENS and ing.pct_ww >= allergen_threshold:
            allergens.append(
                f"{ing.inci_name} ({ing.pct_ww:.4f}% >= {allergen_threshold}% threshold)"
            )

        # Regional rules
        for rule in ing.regulatory_rules or []:
            if rule.get("region") != region:
                continue
            status = str(rule.get("status", "")).lower()
            max_conc = rule.get("max_conc_pct")
            if status == "banned":
                violations.append(f"{ing.inci_name} is BANNED in {region}.")
            elif status == "restricted" and isinstance(max_conc, (int, float)) and ing.pct_ww > float(max_conc):
                violations.append(
                    f"{ing.inci_name} at {ing.pct_ww:.2f}% exceeds {region} max limit of {max_conc}%."
                )

        # Comedogenicity & irritation
        com = props.get("comedogenicity")
        if isinstance(com, (int, float)):
            comedo_scores.append(int(com))
        irr = props.get("irritation_score")
        if isinstance(irr, (int, float)):
            irrit_scores.append(float(irr))

        # Pregnancy / contraindication notes
        contra = props.get("contraindications")
        if isinstance(contra, str) and contra.strip():
            contraindications.append(f"{ing.inci_name}: {contra.strip()}")
        elif any(k in inci_lower for k in ("retinol", "retinal", "tretinoin", "adapalene", "hydroxypinacolone")):
            contraindications.append(f"{ing.inci_name}: Retinoid — avoid during pregnancy/lactation.")

        # Margin of Safety: MoS = NOAEL / SED
        noael = props.get("noael_mg_kg_bw_day")
        if isinstance(noael, (int, float)) and ing.pct_ww > 0:
            dermal_abs = float(props.get("dermal_absorption_pct", 50.0)) / 100.0
            sed = (daily_applied_amount_g * 1000.0 * (ing.pct_ww / 100.0) * dermal_abs) / body_weight_kg
            if sed > 0:
                mos = round(float(noael) / sed, 1)
                mos_map[ing.inci_name] = mos
                if mos < 100.0:
                    violations.append(
                        f"{ing.inci_name} MoS = {mos:.1f} (< 100 SCCS threshold) at {ing.pct_ww:.2f}%."
                    )
        else:
            mos_map[ing.inci_name] = UNKNOWN_VALUE

    if any(isinstance(v, float) for v in mos_map.values()):
        eqs.append(
            r"\text{SED} = \frac{A_{\text{daily}} \cdot C \cdot \text{DA}_p}{\text{BW}}, \quad \text{MoS} = \frac{\text{NOAEL}}{\text{SED}} \ge 100"
        )

    comedo_max: int | str = max(comedo_scores) if comedo_scores else UNKNOWN_VALUE
    if irrit_scores:
        max_irr = max(irrit_scores)
        irrit_label = "Low" if max_irr < 2.0 else ("Moderate" if max_irr < 5.0 else "High")
    else:
        irrit_label = UNKNOWN_VALUE

    return SafetyRegulatoryResult(
        compliant=len(violations) == 0,
        region=region,
        violations=violations,
        allergen_declarations=allergens,
        contraindications=contraindications,
        comedogenicity_max=comedo_max,
        irritation_risk=irrit_label,
        margin_of_safety=mos_map,
        equations_latex=eqs,
    )
