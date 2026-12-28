"""Emulsion science: Required HLB, Blended HLB, O/W vs W/O suitability, and Stokes creaming."""

from dataclasses import dataclass

from app.models.enums import UNKNOWN_VALUE
from app.science.mass_balance import IngredientSpec


@dataclass
class EmulsionResult:
    """Deterministic emulsion stability and HLB balance evaluation."""

    is_emulsion: bool
    required_hlb: float | str
    blended_hlb: float | str
    hlb_match_score: float | str
    emulsion_type_suitability: str
    stokes_creaming_velocity_m_s: float | str
    droplet_size_note: str
    equations_latex: list[str]


def evaluate_emulsion(
    ingredients: list[IngredientSpec],
    droplet_radius_um: float = 2.0,
    continuous_viscosity_pa_s: float = 0.5,
) -> EmulsionResult:
    """Compute Required HLB of oil phase, Blended HLB of emulsifiers, and Stokes creaming rate."""
    oils = [i for i in ingredients if i.functional_role in {"emollient", "oil", "wax"}]
    emulsifiers = [i for i in ingredients if i.functional_role in {"emulsifier", "co_emulsifier"}]

    if not oils or not emulsifiers:
        return EmulsionResult(
            is_emulsion=False,
            required_hlb=UNKNOWN_VALUE,
            blended_hlb=UNKNOWN_VALUE,
            hlb_match_score=UNKNOWN_VALUE,
            emulsion_type_suitability="Not an emulsion (no oil/emulsifier pair)",
            stokes_creaming_velocity_m_s=UNKNOWN_VALUE,
            droplet_size_note="N/A",
            equations_latex=[],
        )

    oil_total = 0.0
    req_hlb_weighted = 0.0
    for oil in oils:
        props = oil.properties or {}
        req = props.get("required_hlb")
        if isinstance(req, (int, float)):
            oil_total += oil.pct_ww
            req_hlb_weighted += oil.pct_ww * float(req)

    emul_total = 0.0
    blend_hlb_weighted = 0.0
    for em in emulsifiers:
        props = em.properties or {}
        hlb = props.get("hlb")
        if isinstance(hlb, (int, float)):
            emul_total += em.pct_ww
            blend_hlb_weighted += em.pct_ww * float(hlb)

    eqs: list[str] = []
    if oil_total <= 0 or emul_total <= 0:
        return EmulsionResult(
            is_emulsion=True,
            required_hlb=UNKNOWN_VALUE,
            blended_hlb=UNKNOWN_VALUE,
            hlb_match_score=UNKNOWN_VALUE,
            emulsion_type_suitability=UNKNOWN_VALUE,
            stokes_creaming_velocity_m_s=UNKNOWN_VALUE,
            droplet_size_note="Missing HLB or Required HLB values in authoritative data.",
            equations_latex=[],
        )

    req_hlb = round(req_hlb_weighted / oil_total, 2)
    blend_hlb = round(blend_hlb_weighted / emul_total, 2)
    diff = abs(blend_hlb - req_hlb)
    # Match score: 100 when diff == 0, drops linearly to 0 at diff >= 5
    match_score = round(max(0.0, 100.0 * (1.0 - diff / 5.0)), 1)

    if 8.0 <= blend_hlb <= 18.0:
        suitability = "O/W (Oil-in-Water) suitable"
    elif 3.0 <= blend_hlb <= 6.5:
        suitability = "W/O (Water-in-Oil) suitable"
    else:
        suitability = "Transitional / W/O-O/W boundary (HLB outside classic 3-6 or 8-18 windows)"

    # Stokes' Law: v = 2 * r^2 * |rho_p - rho_c| * g / (9 * eta)
    r_m = droplet_radius_um * 1e-6
    delta_rho = 120.0  # kg/m^3 typical oil-water density difference (~1000 vs ~880 kg/m^3)
    g = 9.81
    eta = max(continuous_viscosity_pa_s, 1e-3)
    v_stokes = (2.0 * (r_m**2) * delta_rho * g) / (9.0 * eta)

    eqs.append(
        rf"\text{{HLB}}_{{\text{{req}}}} = \frac{{\sum w_i \cdot \text{{HLB}}_{{\text{{req}},i}}}}{{\sum w_i}} = {req_hlb:.2f}"
    )
    eqs.append(
        rf"\text{{HLB}}_{{\text{{blend}}}} = \frac{{\sum w_j \cdot \text{{HLB}}_j}}{{\sum w_j}} = {blend_hlb:.2f}"
    )
    eqs.append(
        rf"v_s = \frac{{2 r^2 (\rho_c - \rho_d) g}}{{9 \eta}} = \frac{{2 ({r_m:.1e})^2 ({delta_rho:.0f}) (9.81)}}{{9 ({eta:.3f})}} = {v_stokes:.3e}\text{{ m/s}}"
    )

    droplet_note = (
        f"At r = {droplet_radius_um:.1f} um, creaming scales with r^2; "
        f"halving droplet radius to {droplet_radius_um/2:.1f} um reduces creaming rate by 4x."
    )

    return EmulsionResult(
        is_emulsion=True,
        required_hlb=req_hlb,
        blended_hlb=blend_hlb,
        hlb_match_score=match_score,
        emulsion_type_suitability=suitability,
        stokes_creaming_velocity_m_s=float(f"{v_stokes:.4e}"),
        droplet_size_note=droplet_note,
        equations_latex=eqs,
    )
