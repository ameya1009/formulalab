"""Phase 2 unit tests against classic textbook cosmetic formulations and edge cases."""

import pytest
from app.models.enums import UNKNOWN_VALUE
from app.science.engine import evaluate_formulation
from app.science.mass_balance import IngredientSpec
from app.science.search import RoleCandidateOption, search_formulations
from app.science.templates import recommend_formulation_plan


def test_textbook_ow_moisturizing_cream() -> None:
    """Standard O/W cream: Water q.s., Glycerin 5%, CCT 12%, Glyceryl Stearate + Polysorbate 60."""
    ingredients = [
        IngredientSpec(
            inci_name="Glycerin",
            functional_role="humectant",
            pct_ww=5.0,
            phase="A",
            cost_per_kg=4.0,
            properties={"logp": -1.76, "ph_min": 3.0, "ph_max": 9.0},
        ),
        IngredientSpec(
            inci_name="Xanthan Gum",
            functional_role="thickener",
            pct_ww=0.4,
            phase="A",
            cost_per_kg=18.0,
            properties={"consistency_k": 3.2, "flow_index_n": 0.35, "yield_stress_pa": 4.5, "ionic_charge": "anionic"},
        ),
        IngredientSpec(
            inci_name="Caprylic/Capric Triglyceride",
            functional_role="emollient",
            pct_ww=12.0,
            phase="B",
            cost_per_kg=12.0,
            properties={"required_hlb": 11.0, "spreading_value": 600.0},
        ),
        IngredientSpec(
            inci_name="Glyceryl Stearate",
            functional_role="emulsifier",
            pct_ww=2.5,
            phase="B",
            cost_per_kg=9.0,
            properties={"hlb": 3.8},
        ),
        IngredientSpec(
            inci_name="Polysorbate 60",
            functional_role="emulsifier",
            pct_ww=2.5,
            phase="B",
            cost_per_kg=11.0,
            properties={"hlb": 14.9},
        ),
        IngredientSpec(
            inci_name="Phenoxyethanol",
            functional_role="preservative",
            pct_ww=0.8,
            phase="C",
            cost_per_kg=15.0,
            properties={"logp": 1.16, "ph_min": 3.0, "ph_max": 10.0},
            regulatory_rules=[{"region": "EU", "status": "restricted", "max_conc_pct": 1.0}],
        ),
    ]

    ev = evaluate_formulation(ingredients, region="EU", batch_size_g=500.0, target_ph_min=5.0, target_ph_max=6.0)
    assert ev.feasible is True
    assert ev.mass_balance.total_pct == pytest.approx(100.0)
    assert ev.mass_balance.water_qs_pct == pytest.approx(76.8)
    assert ev.mass_balance.inci_declaration[0] == "Aqua"

    # Blended HLB = (2.5*3.8 + 2.5*14.9)/5 = 9.35 vs required 11.0
    assert ev.emulsion.is_emulsion is True
    assert ev.emulsion.required_hlb == pytest.approx(11.0)
    assert ev.emulsion.blended_hlb == pytest.approx(9.35)
    assert "O/W" in ev.emulsion.emulsion_type_suitability

    # Rheology: shear-thinning curve populated
    assert isinstance(ev.rheology.viscosity_at_10s_cp, float)
    assert len(ev.rheology.shear_rate_curve) == 9
    assert ev.rheology.shear_rate_curve[0]["viscosity_cp"] > ev.rheology.shear_rate_curve[-1]["viscosity_cp"]
    assert len(ev.all_equations_latex) >= 4


def test_niacinamide_ascorbic_acid_and_ionic_incompatibility() -> None:
    """Detect pH window clash, niacinamide+ascorbic acid interaction, and anionic/cationic clash."""
    ingredients = [
        IngredientSpec(
            inci_name="Ascorbic Acid",
            functional_role="active",
            pct_ww=10.0,
            phase="C",
            properties={"ph_min": 2.5, "ph_max": 3.5, "oxidation_risk": True, "activation_energy_j_mol": 75000.0},
        ),
        IngredientSpec(
            inci_name="Niacinamide",
            functional_role="active",
            pct_ww=4.0,
            phase="C",
            properties={"ph_min": 5.0, "ph_max": 7.0},
        ),
        IngredientSpec(
            inci_name="Carbomer",
            functional_role="thickener",
            pct_ww=0.5,
            phase="A",
            properties={"ionic_charge": "anionic"},
        ),
        IngredientSpec(
            inci_name="Cetrimonium Chloride",
            functional_role="emulsifier",
            pct_ww=1.0,
            phase="B",
            properties={"ionic_charge": "cationic"},
        ),
    ]
    ev = evaluate_formulation(ingredients)
    assert ev.feasible is False
    categories = {issue.category for issue in ev.compatibility.issues}
    assert "ph_window" in categories
    assert "ionic_incompatibility" in categories
    assert "active_interaction" in categories
    assert ev.compatibility.needs_antioxidant is True
    assert isinstance(ev.stability.estimated_shelf_life_months, float)


def test_eu_allergen_regulatory_limit_and_mos() -> None:
    """Verify EU 26 allergen threshold, max conc violation, and MoS calculation vs UNKNOWN."""
    ingredients = [
        IngredientSpec(
            inci_name="Limonene",
            functional_role="fragrance",
            pct_ww=0.05,
            phase="C",
            properties={"noael_mg_kg_bw_day": 250.0, "dermal_absorption_pct": 50.0},
        ),
        IngredientSpec(
            inci_name="Salicylic Acid",
            functional_role="active",
            pct_ww=3.0,  # Exceeds 2.0% EU limit
            phase="C",
            regulatory_rules=[{"region": "EU", "status": "restricted", "max_conc_pct": 2.0}],
        ),
    ]
    ev = evaluate_formulation(ingredients, region="EU", is_leave_on=True)
    assert ev.feasible is False
    assert ev.safety_regulatory.compliant is False
    assert any("Limonene" in a for a in ev.safety_regulatory.allergen_declarations)
    assert any("Salicylic Acid" in v for v in ev.safety_regulatory.violations)
    assert isinstance(ev.safety_regulatory.margin_of_safety["Limonene"], float)
    assert ev.safety_regulatory.margin_of_safety["Salicylic Acid"] == UNKNOWN_VALUE


def test_combination_search_ranks_feasible_first() -> None:
    """Search across candidate options ranks compliant formulations above non-compliant ones."""
    pool = {
        "humectant": [
            RoleCandidateOption("Glycerin", "humectant", 3.0, 5.0, "A", 4.0, {"logp": -1.76}),
        ],
        "active": [
            RoleCandidateOption(
                "Salicylic Acid",
                "active",
                3.0,
                4.0,
                "C",
                25.0,
                regulatory_rules=[{"region": "EU", "status": "restricted", "max_conc_pct": 2.0}],
            ),
            RoleCandidateOption(
                "Niacinamide",
                "active",
                2.0,
                4.0,
                "C",
                30.0,
                properties={"ph_min": 5.0, "ph_max": 7.0},
            ),
        ],
    }
    ranked = search_formulations(pool, region="EU", target_ph_min=5.0, target_ph_max=6.5)
    assert len(ranked) == 2
    assert ranked[0].feasible is True
    assert ranked[1].feasible is False


def test_recommend_specific_cream_plan() -> None:
    """Recommends materials, equipment, and 4-step making guide for a requested cream."""
    plan = recommend_formulation_plan("Niacinamide Brightening Cream", region="EU", batch_size_g=500.0)
    assert "Niacinamide" in plan.template_name
    assert "active" in plan.candidates_by_role
    assert len(plan.equipment_needed) >= 5
    assert len(plan.detailed_steps) == 4
    assert plan.evaluation.feasible is True
    assert plan.evaluation.mass_balance.total_pct == pytest.approx(100.0)
