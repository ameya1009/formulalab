export interface ProvenanceRecord {
  id: string;
  source_name: string;
  source_url_or_doi: string;
  retrieved_at: string;
  confidence_level: 'high' | 'medium' | 'low' | 'user_supplied';
  is_user_supplied: boolean;
  license_tag?: string | null;
  raw_snapshot_hash?: string | null;
}

export interface RoleCandidateOption {
  inci_name: string;
  functional_role: string;
  min_pct: number;
  max_pct: number;
  phase: 'A' | 'B' | 'C';
  cost_per_kg: number | null;
  cas_number?: string | null;
  molecular_formula?: string | null;
  smiles?: string | null;
  pubchem_cid?: number | null;
  properties?: Record<string, number | string>;
  regulatory_rules?: Array<{
    region: string;
    status: string;
    max_conc_pct?: number | null;
  }>;
  provenance?: ProvenanceRecord | null;
}

export interface FormulationEvaluation {
  feasible: boolean;
  overall_score: number;
  mass_balance: {
    valid: boolean;
    total_pct: number;
    water_qs_pct: number;
    items_per_100g: Array<{
      inci_name: string;
      functional_role: string;
      phase: string;
      pct_ww: number;
      grams_per_100g: number;
    }>;
    items_per_batch: Array<{
      inci_name: string;
      functional_role: string;
      phase: string;
      pct_ww: number;
      grams_per_batch: number;
      cas_number?: string;
      molecular_formula?: string;
      smiles?: string;
      pubchem_cid?: number | null;
    }>;
    inci_declaration: string[];
    equations_latex: string[];
    errors: string[];
  };
  emulsion: {
    is_emulsion: boolean;
    required_hlb: number | string;
    blended_hlb: number | string;
    hlb_match_score: number | string;
    emulsion_type_suitability: string;
    stokes_creaming_velocity_m_s: number | string;
    droplet_size_note: string;
    equations_latex: string[];
  };
  compatibility: {
    feasible_ph_window: [number, number] | null;
    issues: Array<{
      severity: string;
      category: string;
      ingredients: string[];
      message: string;
    }>;
    needs_chelator: boolean;
    needs_antioxidant: boolean;
    light_sensitive: boolean;
  };
  rheology: {
    viscosity_at_10s_cp: number | string;
    yield_stress_pa: number | string;
    shear_rate_curve: Array<{ shear_rate_s: number; viscosity_cp: number }>;
    sensory_profile: Record<string, number | string>;
    sensory_confidence: number | string;
    equations_latex: string[];
  };
  stability: {
    estimated_shelf_life_months: number | string;
    limiting_active: string | null;
    freeze_thaw_risk: string;
    elevated_temp_risk: string;
    arrhenius_curve: Array<{ temp_c: number; t90_months: number }>;
  };
  safety_regulatory: {
    compliant: boolean;
    region: string;
    violations: string[];
    allergen_declarations: string[];
    contraindications: string[];
    comedogenicity_max: number | string;
    irritation_risk: string;
    margin_of_safety: Record<string, number | string>;
  };
  cost_process: {
    cost_per_100g: number | string;
    cost_per_batch: number | string;
    cost_breakdown: Array<{ inci_name: string; pct_ww: number; cost_per_100g: number | string }>;
    process_steps: Array<{ phase: string; ingredients: string[]; temperature_c: string; guidance: string }>;
  };
  all_equations_latex: string[];
  pros: string[];
  cons: string[];
}

export interface SearchResponse {
  disclaimer: string;
  cold_start_mode: boolean;
  count: number;
  results: FormulationEvaluation[];
}
