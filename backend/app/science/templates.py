"""Deterministic formulation brief matcher: recommends materials, equipment, and making steps."""

from dataclasses import dataclass

from app.science.engine import ScienceEvaluation, evaluate_formulation
from app.science.mass_balance import IngredientSpec
from app.science.search import RoleCandidateOption


@dataclass
class FormulationPlan:
    """Complete materials list, equipment, deterministic evaluation, and making steps."""

    template_name: str
    rationale: str
    equipment_needed: list[str]
    candidates_by_role: dict[str, list[dict]]
    detailed_steps: list[dict]
    evaluation: ScienceEvaluation


def _make_standard_ow_hydrating_cream() -> tuple[str, str, dict[str, list[RoleCandidateOption]]]:
    name = "Classic O/W Hydrating Moisturizing Cream"
    rationale = (
        "Balanced O/W emulsion using Glycerin (humectant), Caprylic/Capric Triglyceride (light emollient, "
        "Required HLB 11.0), Polysorbate 60 + Glyceryl Stearate (blended HLB ~10.5), Xanthan Gum (shear-thinning "
        "stabilizer), and Phenoxyethanol (broad-spectrum preservative)."
    )
    pool: dict[str, list[RoleCandidateOption]] = {
        "humectant": [
            RoleCandidateOption(
                inci_name="Glycerin",
                functional_role="humectant",
                min_pct=3.0,
                max_pct=5.0,
                phase="A",
                cost_per_kg=4.0,
                cas_number="56-81-5",
                molecular_formula="C3H8O3",
                smiles="C(C(CO)O)O",
                pubchem_cid=753,
                properties={"logp": -1.76, "ph_min": 3.0, "ph_max": 9.0},
            )
        ],
        "thickener": [
            RoleCandidateOption(
                inci_name="Xanthan Gum",
                functional_role="thickener",
                min_pct=0.3,
                max_pct=0.5,
                phase="A",
                cost_per_kg=18.0,
                cas_number="11138-66-2",
                molecular_formula="Polysaccharide (biopolymer)",
                properties={"consistency_k": 3.2, "flow_index_n": 0.35, "yield_stress_pa": 4.5},
            )
        ],
        "emollient": [
            RoleCandidateOption(
                inci_name="Caprylic/Capric Triglyceride",
                functional_role="emollient",
                min_pct=10.0,
                max_pct=14.0,
                phase="B",
                cost_per_kg=12.0,
                cas_number="73398-61-5",
                molecular_formula="Mixture (C8-C10 triglycerides)",
                properties={"required_hlb": 11.0, "spreading_value": 600.0},
            )
        ],
        "emulsifier": [
            RoleCandidateOption(
                inci_name="Polysorbate 60",
                functional_role="emulsifier",
                min_pct=2.5,
                max_pct=3.5,
                phase="B",
                cost_per_kg=11.0,
                cas_number="9005-67-8",
                molecular_formula="Polymeric ethoxylated sorbitan monostearate",
                properties={"hlb": 14.9},
            )
        ],
        "co_emulsifier": [
            RoleCandidateOption(
                inci_name="Glyceryl Stearate",
                functional_role="co_emulsifier",
                min_pct=1.5,
                max_pct=2.5,
                phase="B",
                cost_per_kg=9.0,
                cas_number="31566-31-1",
                molecular_formula="C21H42O4",
                smiles="CCCCCCCCCCCCCCCCCC(=O)OCC(CO)O",
                pubchem_cid=24699,
                properties={"hlb": 3.8},
            )
        ],
        "preservative": [
            RoleCandidateOption(
                inci_name="Phenoxyethanol",
                functional_role="preservative",
                min_pct=0.6,
                max_pct=0.9,
                phase="C",
                cost_per_kg=15.0,
                cas_number="122-99-6",
                molecular_formula="C8H10O2",
                smiles="C1=CC=C(C=C1)OCCO",
                pubchem_cid=31236,
                properties={"logp": 1.16, "ph_min": 3.0, "ph_max": 10.0},
                regulatory_rules=[{"region": "EU", "status": "restricted", "max_conc_pct": 1.0}],
            )
        ],
    }
    return name, rationale, pool


def _make_niacinamide_brightening_cream() -> tuple[str, str, dict[str, list[RoleCandidateOption]]]:
    name, _, pool = _make_standard_ow_hydrating_cream()
    name = "Niacinamide 4% Barrier & Brightening O/W Cream"
    rationale = (
        "O/W cream targeting uneven tone and barrier support with 4% Niacinamide (optimal pH 5.0-7.0, "
        "added in cool-down Phase C below 40 C) paired with Glycerin and Caprylic/Capric Triglyceride."
    )
    pool["active"] = [
        RoleCandidateOption(
            inci_name="Niacinamide",
            functional_role="active",
            min_pct=3.5,
            max_pct=4.5,
            phase="C",
            cost_per_kg=28.0,
            cas_number="98-92-0",
            molecular_formula="C6H6N2O",
            smiles="C1=CC(=CN=C1)C(=O)N",
            pubchem_cid=936,
            properties={"logp": -0.37, "ph_min": 5.0, "ph_max": 7.0},
        )
    ]
    return name, rationale, pool


def _make_rich_barrier_cream() -> tuple[str, str, dict[str, list[RoleCandidateOption]]]:
    name, _, pool = _make_standard_ow_hydrating_cream()
    name = "Rich Barrier-Repair Cream (Shea Butter + Squalane)"
    rationale = (
        "Higher-oil-phase O/W barrier cream combining Butyrospermum Parkii (Shea) Butter and Squalane "
        "with Panthenol (pro-vitamin B5) for dry or compromised skin."
    )
    pool["emollient"] = [
        RoleCandidateOption(
            inci_name="Butyrospermum Parkii Butter",
            functional_role="emollient",
            min_pct=8.0,
            max_pct=12.0,
            phase="B",
            cost_per_kg=16.0,
            cas_number="194043-92-0",
            molecular_formula="Natural triglyceride/unsaponifiable lipid mixture",
            properties={"required_hlb": 8.0, "spreading_value": 250.0},
        )
    ]
    pool["active"] = [
        RoleCandidateOption(
            inci_name="Panthenol",
            functional_role="active",
            min_pct=1.5,
            max_pct=2.5,
            phase="C",
            cost_per_kg=35.0,
            cas_number="81-13-0",
            molecular_formula="C9H19NO4",
            smiles="CC(C)(CO)C(C(=O)NCCCO)O",
            pubchem_cid=4678,
            properties={"logp": -1.06, "ph_min": 4.0, "ph_max": 7.0},
        )
    ]
    return name, rationale, pool


def _make_salicylic_anti_acne_cream() -> tuple[str, str, dict[str, list[RoleCandidateOption]]]:
    name, _, pool = _make_standard_ow_hydrating_cream()
    name = "Salicylic Acid 1.5% Clarifying Gel-Cream"
    rationale = (
        "Lightweight O/W gel-cream with 1.5% Salicylic Acid (within EU 2.0% / US OTC 0.5-2.0% limits, "
        "formulated at pH 3.5-4.0 for keratolytic efficacy)."
    )
    pool["emollient"] = [
        RoleCandidateOption(
            inci_name="Caprylic/Capric Triglyceride",
            functional_role="emollient",
            min_pct=5.0,
            max_pct=7.0,
            phase="B",
            cost_per_kg=12.0,
            cas_number="73398-61-5",
            molecular_formula="Mixture (C8-C10 triglycerides)",
            properties={"required_hlb": 11.0, "spreading_value": 600.0},
        )
    ]
    pool["active"] = [
        RoleCandidateOption(
            inci_name="Salicylic Acid",
            functional_role="active",
            min_pct=1.0,
            max_pct=2.0,
            phase="C",
            cost_per_kg=22.0,
            cas_number="69-72-7",
            molecular_formula="C7H6O3",
            smiles="C1=CC=C(C(=C1)C(=O)O)O",
            pubchem_cid=338,
            properties={"logp": 2.26, "ph_min": 3.0, "ph_max": 4.2},
            regulatory_rules=[
                {"region": "EU", "status": "restricted", "max_conc_pct": 2.0},
                {"region": "INDIA_CDSCO_BIS", "status": "restricted", "max_conc_pct": 2.0},
            ],
        )
    ]
    return name, rationale, pool


def recommend_formulation_plan(
    goal_text: str,
    region: str = "EU",
    batch_size_g: float = 1000.0,
    target_ph_min: float | None = None,
    target_ph_max: float | None = None,
) -> FormulationPlan:
    """Match a user's requested cream/product to an authoritative starter formula, materials, and steps."""
    q = goal_text.lower()
    if any(k in q for k in ("acne", "salicylic", "bha", "blemish", "clarifying", "oily")):
        tpl_name, rationale, pool = _make_salicylic_anti_acne_cream()
        ph_lo = target_ph_min if target_ph_min is not None else 3.5
        ph_hi = target_ph_max if target_ph_max is not None else 4.0
    elif any(k in q for k in ("barrier", "dry", "rich", "shea", "repair", "panthenol")):
        tpl_name, rationale, pool = _make_rich_barrier_cream()
        ph_lo = target_ph_min if target_ph_min is not None else 5.0
        ph_hi = target_ph_max if target_ph_max is not None else 6.0
    elif any(k in q for k in ("niacinamide", "bright", "tone", "pigment", "spot", "vitamin b3")):
        tpl_name, rationale, pool = _make_niacinamide_brightening_cream()
        ph_lo = target_ph_min if target_ph_min is not None else 5.0
        ph_hi = target_ph_max if target_ph_max is not None else 6.5
    else:
        tpl_name, rationale, pool = _make_standard_ow_hydrating_cream()
        ph_lo = target_ph_min if target_ph_min is not None else 5.0
        ph_hi = target_ph_max if target_ph_max is not None else 6.0

    specs: list[IngredientSpec] = []
    serialized_pool: dict[str, list[dict]] = {}
    for role, opts in pool.items():
        serialized_pool[role] = []
        for opt in opts:
            serialized_pool[role].append(opt.__dict__)
            specs.append(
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
            )

    ev = evaluate_formulation(
        specs,
        region=region,
        batch_size_g=batch_size_g,
        target_ph_min=ph_lo,
        target_ph_max=ph_hi,
    )

    equipment = [
        "Analytical balance (0.01 g precision) for actives/preservatives & benchtop scale for bulk phases",
        "2x Stainless steel or borosilicate glass beakers (Phase A & Phase B)",
        "Water bath or temperature-controlled hotplate (capable of 70–75 °C)",
        "Overhead propeller stirrer (300–600 rpm) for polymer hydration & cool-down",
        "Rotor-stator high-shear homogenizer (3,000–5,000 rpm) for emulsification",
        "Calibrated pH meter (2-point buffer calibrated pH 4.0 & 7.0) and thermometer",
        "Sanitized opaque/airless jars or tubes for finished cream",
    ]

    phase_a_items = [i for i in ev.mass_balance.items_per_batch if i["phase"] == "A"]
    phase_b_items = [i for i in ev.mass_balance.items_per_batch if i["phase"] == "B"]
    phase_c_items = [i for i in ev.mass_balance.items_per_batch if i["phase"] == "C"]

    def _fmt(items: list[dict]) -> str:
        return ", ".join(f"{x['inci_name']} ({x['grams_per_batch']} g / {x['pct_ww']}%)" for x in items)

    detailed_steps = [
        {
            "step": 1,
            "phase": "A",
            "title": "Prepare Water Phase (Phase A)",
            "temperature_c": "25 → 75 °C",
            "mixing": "Propeller stirrer 400–500 rpm",
            "materials": _fmt(phase_a_items),
            "instruction": (
                "Weigh Aqua into the main beaker. Pre-disperse Xanthan Gum in Glycerin (slurry) to prevent "
                "lumping, add to Aqua under propeller stirring until fully hydrated, then heat to 70–75 °C."
            ),
            "qc_check": "Uniform, lump-free translucent gel at 70–75 °C.",
        },
        {
            "step": 2,
            "phase": "B",
            "title": "Melt & Blend Oil Phase (Phase B)",
            "temperature_c": "70–75 °C",
            "mixing": "Gentle stirring 200–300 rpm",
            "materials": _fmt(phase_b_items),
            "instruction": (
                "In a separate beaker, combine emollients and emulsifiers. Heat to 70–75 °C until all waxes/solids "
                "are completely melted and the oil phase is clear and homogeneous."
            ),
            "qc_check": "Clear, single-phase molten oil at 70–75 °C (match Phase A within ±2 °C).",
        },
        {
            "step": 3,
            "phase": "A+B",
            "title": "Emulsify & Homogenize",
            "temperature_c": "70–75 °C",
            "mixing": "Rotor-stator homogenizer 3,500–4,500 rpm for 3–5 min",
            "materials": "Phase B slowly poured into Phase A",
            "instruction": (
                "With the homogenizer running in Phase A, slowly pour Phase B into Phase A in a steady stream. "
                "Homogenize for 3–5 minutes to form fine O/W droplets, then switch to sweep/propeller agitation (250 rpm) while cooling."
            ),
            "qc_check": "Smooth, glossy white emulsion with no free oil droplets.",
        },
        {
            "step": 4,
            "phase": "C",
            "title": "Cool-Down, Actives, Preservative & pH Adjustment",
            "temperature_c": "< 40 °C",
            "mixing": "Propeller stirrer 200–300 rpm",
            "materials": _fmt(phase_c_items),
            "instruction": (
                f"Cool emulsion below 40 °C. Add Phase C heat-sensitive actives and preservative one by one, mixing 5 min "
                f"between additions. Compensate for water evaporation if needed, and adjust pH to {ph_lo:.1f}–{ph_hi:.1f} "
                "(e.g., 10% Citric Acid or 10% NaOH solution q.s.)."
            ),
            "qc_check": f"Final pH {ph_lo:.1f}–{ph_hi:.1f}, target viscosity, no air entrapment.",
        },
    ]

    return FormulationPlan(
        template_name=tpl_name,
        rationale=rationale,
        equipment_needed=equipment,
        candidates_by_role=serialized_pool,
        detailed_steps=detailed_steps,
        evaluation=ev,
    )
