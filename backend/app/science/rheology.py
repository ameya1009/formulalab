"""Rheology & texture: Herschel-Bulkley viscosity curve, yield stress, and sensory profile."""

from dataclasses import dataclass, field

from app.models.enums import UNKNOWN_VALUE
from app.science.mass_balance import IngredientSpec


@dataclass
class RheologyResult:
    """Herschel-Bulkley / Power-Law rheology and sensory descriptor estimates."""

    viscosity_at_10s_cp: float | str
    yield_stress_pa: float | str
    flow_index_n: float | str
    consistency_k_pa_sn: float | str
    shear_rate_curve: list[dict] = field(default_factory=list)
    sensory_profile: dict = field(default_factory=dict)
    sensory_confidence: float | str = UNKNOWN_VALUE
    equations_latex: list[str] = field(default_factory=list)


def evaluate_rheology_and_texture(ingredients: list[IngredientSpec]) -> RheologyResult:
    """Compute Herschel-Bulkley viscosity and emollient-driven sensory descriptors."""
    thickeners = [i for i in ingredients if i.functional_role == "thickener"]
    emollients = [i for i in ingredients if i.functional_role == "emollient"]

    k_total = 0.0
    tau0_total = 0.0
    n_weighted = 0.0
    thickener_conc_sum = 0.0
    has_rheology_params = False

    for th in thickeners:
        props = th.properties or {}
        k_val = props.get("consistency_k")
        n_val = props.get("flow_index_n")
        tau0_val = props.get("yield_stress_pa", 0.0)
        if isinstance(k_val, (int, float)) and isinstance(n_val, (int, float)):
            has_rheology_params = True
            # Power-law scaling with concentration (typical c^2.0 for hydrocolloids/polymers)
            scale = (th.pct_ww / 1.0) ** 1.8
            k_total += float(k_val) * scale
            tau0_total += float(tau0_val) * (th.pct_ww / 1.0) if isinstance(tau0_val, (int, float)) else 0.0
            n_weighted += float(n_val) * th.pct_ww
            thickener_conc_sum += th.pct_ww

    eqs: list[str] = []
    if not has_rheology_params or thickener_conc_sum <= 0:
        visc_10_cp: float | str = UNKNOWN_VALUE
        yield_pa: float | str = UNKNOWN_VALUE
        n_eff: float | str = UNKNOWN_VALUE
        k_eff: float | str = UNKNOWN_VALUE
        curve: list[dict] = []
    else:
        n_eff = round(n_weighted / thickener_conc_sum, 3)
        k_eff = round(k_total, 4)
        yield_pa = round(tau0_total, 2)

        shear_rates = [0.1, 0.5, 1.0, 5.0, 10.0, 50.0, 100.0, 500.0, 1000.0]
        curve = []
        for sr in shear_rates:
            # eta(gamma_dot) = tau0 / gamma_dot + K * gamma_dot^(n - 1) [Pa.s -> *1000 for cP]
            eta_pas = (yield_pa / sr) + k_eff * (sr ** (n_eff - 1.0))
            curve.append({"shear_rate_s": sr, "viscosity_cp": round(eta_pas * 1000.0, 1)})

        visc_10_pas = (yield_pa / 10.0) + k_eff * (10.0 ** (n_eff - 1.0))
        visc_10_cp = round(visc_10_pas * 1000.0, 1)

        eqs.append(
            rf"\eta(\dot{{\gamma}}) = \frac{{\tau_0}}{{\dot{{\gamma}}}} + K \dot{{\gamma}}^{{n - 1}} = \frac{{{yield_pa:.2f}}}{{\dot{{\gamma}}}} + {k_eff:.3f}\,\dot{{\gamma}}^{{{n_eff - 1.0:.2f}}}"
        )

    # Sensory descriptors derived from emollient spreading values + viscosity
    spread_vals = [
        (e.pct_ww, float(e.properties["spreading_value"]))
        for e in emollients
        if e.properties and isinstance(e.properties.get("spreading_value"), (int, float))
    ]
    humectant_pct = sum(i.pct_ww for i in ingredients if i.functional_role == "humectant")
    oil_pct = sum(i.pct_ww for i in emollients)

    if not spread_vals and visc_10_cp == UNKNOWN_VALUE:
        sensory = {
            "spreadability": UNKNOWN_VALUE,
            "greasiness": UNKNOWN_VALUE,
            "absorption": UNKNOWN_VALUE,
            "tackiness": UNKNOWN_VALUE,
            "slip": UNKNOWN_VALUE,
            "cushion": UNKNOWN_VALUE,
        }
        sensory_conf: float | str = UNKNOWN_VALUE
    else:
        avg_spread = (
            sum(w * s for w, s in spread_vals) / sum(w for w, _ in spread_vals)
            if spread_vals
            else 500.0
        )
        # Normalize to 0-10 scale
        spread_score = round(min(10.0, max(1.0, avg_spread / 150.0)), 1)
        greasiness = round(min(10.0, max(0.5, (oil_pct / 4.0) * (1.0 - min(avg_spread, 1500.0) / 3000.0))), 1)
        absorption = round(min(10.0, max(1.0, 10.0 - greasiness * 0.7)), 1)
        tackiness = round(min(10.0, max(0.5, humectant_pct * 0.6)), 1)
        slip = round(min(10.0, max(1.0, spread_score * 0.85)), 1)
        visc_num = float(visc_10_cp) if isinstance(visc_10_cp, (int, float)) else 2000.0
        cushion = round(min(10.0, max(1.0, (visc_num / 4000.0) * 6.0 + (oil_pct / 20.0) * 3.0)), 1)

        sensory = {
            "spreadability": spread_score,
            "greasiness": greasiness,
            "absorption": absorption,
            "tackiness": tackiness,
            "slip": slip,
            "cushion": cushion,
        }
        # Explicit confidence reflects how much underlying data was present
        conf = 0.4
        if spread_vals:
            conf += 0.3
        if isinstance(visc_10_cp, (int, float)):
            conf += 0.2
        sensory_conf = round(conf, 2)

    return RheologyResult(
        viscosity_at_10s_cp=visc_10_cp,
        yield_stress_pa=yield_pa,
        flow_index_n=n_eff,
        consistency_k_pa_sn=k_eff,
        shear_rate_curve=curve,
        sensory_profile=sensory,
        sensory_confidence=sensory_conf,
        equations_latex=eqs,
    )
