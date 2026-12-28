"""Compatibility matrix: pH windows, ionic clashes, preservative efficacy, oxidation/light flags."""

from dataclasses import dataclass, field

from app.science.mass_balance import IngredientSpec


@dataclass
class CompatibilityIssue:
    """Single detected chemical, physical, or preservative incompatibility."""

    severity: str  # "critical" | "warning" | "info"
    category: str
    ingredients: list[str]
    message: str


@dataclass
class CompatibilityResult:
    """Overall formulation compatibility assessment."""

    feasible_ph_window: tuple[float, float] | None
    issues: list[CompatibilityIssue] = field(default_factory=list)
    needs_chelator: bool = False
    needs_antioxidant: bool = False
    light_sensitive: bool = False


def evaluate_compatibility(
    ingredients: list[IngredientSpec],
    target_ph_min: float | None = None,
    target_ph_max: float | None = None,
) -> CompatibilityResult:
    """Check pH overlap, ionic incompatibilities, preservative pH, and oxidation/chelator needs."""
    issues: list[CompatibilityIssue] = []

    ph_low = target_ph_min if target_ph_min is not None else 3.0
    ph_high = target_ph_max if target_ph_max is not None else 8.5

    anionic_names: list[str] = []
    cationic_names: list[str] = []
    has_chelator = any(i.functional_role == "chelator" for i in ingredients)
    has_antioxidant = any(i.functional_role == "antioxidant" for i in ingredients)
    oxidation_prone: list[str] = []
    light_sensitive = False

    inci_lower_set = {i.inci_name.strip().lower(): i for i in ingredients}

    for ing in ingredients:
        props = ing.properties or {}
        p_min = props.get("ph_min")
        p_max = props.get("ph_max")
        if isinstance(p_min, (int, float)):
            ph_low = max(ph_low, float(p_min))
        if isinstance(p_max, (int, float)):
            ph_high = min(ph_high, float(p_max))

        charge = str(props.get("ionic_charge", "")).lower()
        if charge == "anionic":
            anionic_names.append(ing.inci_name)
        elif charge == "cationic":
            cationic_names.append(ing.inci_name)

        if props.get("oxidation_risk") in (True, "high", "true", "True"):
            oxidation_prone.append(ing.inci_name)
        if props.get("light_sensitive") in (True, "high", "true", "True"):
            light_sensitive = True

    feasible_window: tuple[float, float] | None = (round(ph_low, 2), round(ph_high, 2)) if ph_low <= ph_high else None
    if feasible_window is None:
        issues.append(
            CompatibilityIssue(
                severity="critical",
                category="ph_window",
                ingredients=[i.inci_name for i in ingredients],
                message=f"No overlapping feasible pH window (computed lower bound {ph_low:.2f} > upper bound {ph_high:.2f}).",
            )
        )

    if anionic_names and cationic_names:
        issues.append(
            CompatibilityIssue(
                severity="critical",
                category="ionic_incompatibility",
                ingredients=anionic_names + cationic_names,
                message=f"Anionic ({', '.join(anionic_names)}) and cationic ({', '.join(cationic_names)}) ingredients may form insoluble complexes/precipitates.",
            )
        )

    # Known classic active interactions
    if "niacinamide" in inci_lower_set and ("ascorbic acid" in inci_lower_set or "l-ascorbic acid" in inci_lower_set):
        issues.append(
            CompatibilityIssue(
                severity="warning",
                category="active_interaction",
                ingredients=["Niacinamide", "Ascorbic Acid"],
                message="Niacinamide + L-Ascorbic Acid at low pH (<4.0) can hydrolyze to nicotinic acid (flushing risk) and form charge-transfer complexes.",
            )
        )

    # Preservative pH checks
    for pres in [i for i in ingredients if i.functional_role == "preservative"]:
        p_name = pres.inci_name.lower()
        if ("sorbate" in p_name or "benzoate" in p_name) and ph_high > 5.5:
            issues.append(
                CompatibilityIssue(
                    severity="warning",
                    category="preservative_efficacy",
                    ingredients=[pres.inci_name],
                    message=f"{pres.inci_name} loses antimicrobial efficacy above pH 5.5 (requires unionized acid form).",
                )
            )
        if "phenoxyethanol" in p_name:
            # Partitioning note in high-oil/ethoxylated systems
            oil_sum = sum(i.pct_ww for i in ingredients if i.functional_role == "emollient")
            if oil_sum > 25.0:
                issues.append(
                    CompatibilityIssue(
                        severity="info",
                        category="preservative_partitioning",
                        ingredients=[pres.inci_name],
                        message="High oil phase (>25%) may partition phenoxyethanol into oil droplets; verify aqueous-phase availability via challenge test.",
                    )
                )

    needs_chelator = not has_chelator and (len(oxidation_prone) > 0 or any(i.functional_role == "preservative" for i in ingredients))
    if needs_chelator:
        issues.append(
            CompatibilityIssue(
                severity="info",
                category="chelator_recommendation",
                ingredients=[],
                message="Consider adding a chelator (e.g., Disodium EDTA or Sodium Phytate) to bind trace metal ions and boost preservative/antioxidant stability.",
            )
        )

    needs_antioxidant = len(oxidation_prone) > 0 and not has_antioxidant
    if needs_antioxidant:
        issues.append(
            CompatibilityIssue(
                severity="warning",
                category="oxidation_risk",
                ingredients=oxidation_prone,
                message=f"Oxidation-sensitive ingredients ({', '.join(oxidation_prone)}) present without a dedicated antioxidant.",
            )
        )

    return CompatibilityResult(
        feasible_ph_window=feasible_window,
        issues=issues,
        needs_chelator=needs_chelator,
        needs_antioxidant=needs_antioxidant,
        light_sensitive=light_sensitive,
    )
