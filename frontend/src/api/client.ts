import type { FormulationEvaluation, RoleCandidateOption, SearchResponse } from '../types/formulalab';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '/api/v1';

export async function recommendCreamPlan(payload: {
  goal_text: string;
  region: string;
  batch_size_g: number;
  target_ph_min?: number;
  target_ph_max?: number;
}): Promise<{
  disclaimer: string;
  cold_start_mode: boolean;
  template_name: string;
  rationale: string;
  equipment_needed: string[];
  candidates_by_role: Record<string, RoleCandidateOption[]>;
  detailed_steps: Array<{
    step: number;
    phase: string;
    title: string;
    temperature_c: string;
    mixing: string;
    materials: string;
    instruction: string;
    qc_check: string;
  }>;
  evaluation: FormulationEvaluation;
}> {
  const res = await fetch(`${API_BASE}/formulations/recommend`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Recommendation failed (${res.status}): ${await res.text()}`);
  }
  return res.json();
}

export async function searchFormulations(payload: {
  candidates_by_role: Record<string, RoleCandidateOption[]>;
  region: string;
  batch_size_g: number;
  target_ph_min?: number;
  target_ph_max?: number;
  cost_cap_per_kg?: number;
}): Promise<SearchResponse> {
  const res = await fetch(`${API_BASE}/formulations/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Search failed (${res.status}): ${await res.text()}`);
  }
  return res.json();
}

export async function runBayesianOptimization(payload: {
  candidates_by_role: Record<string, RoleCandidateOption[]>;
  region: string;
  n_trials: number;
  target_ph_min?: number;
  target_ph_max?: number;
}): Promise<{
  disclaimer: string;
  total_trials: number;
  pareto_count: number;
  proposals: Array<{
    trial_number: number;
    ingredients: Array<{ inci_name: string; role: string; pct_ww: number }>;
    science_score: number;
    cost_per_100g: number;
    feasible: boolean;
    is_pareto_optimal: boolean;
  }>;
}> {
  const res = await fetch(`${API_BASE}/ml/optimize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Optimization failed (${res.status}): ${await res.text()}`);
  }
  return res.json();
}

export async function fetchModelMetrics(): Promise<{
  cold_start_mode: boolean;
  message?: string;
  models: Array<{
    id: string;
    target_property: string;
    model_type: string;
    training_sample_count: number;
    cv_rmse: number | null;
    cv_mae: number | null;
    cv_r2: number | null;
    trained_at: string;
  }>;
}> {
  const res = await fetch(`${API_BASE}/ml/models/metrics`);
  if (!res.ok) {
    throw new Error(`Failed to fetch model metrics (${res.status})`);
  }
  return res.json();
}

export async function logLabBatch(payload: {
  batch_size_g: number;
  measured_ph?: number;
  measured_viscosity_cp?: number;
  shear_rate_s?: number;
  stability_notes?: string;
}): Promise<{ id: string; logged_at: string }> {
  const res = await fetch(`${API_BASE}/ml/lab-batches`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Failed to log batch (${res.status})`);
  }
  return res.json();
}

export async function bulkImportIngredients(file: File): Promise<{
  created_ingredients: number;
  updated_ingredients: number;
  properties_added: number;
  errors: string[];
}> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API_BASE}/ingredients/bulk-import`, {
    method: 'POST',
    body: form,
  });
  if (!res.ok) {
    throw new Error(`Bulk import failed (${res.status})`);
  }
  return res.json();
}

export async function fetchAuthoritativeIngredient(inci: string): Promise<{
  inci_name: string;
  pubchem: {
    found: boolean;
    source_url: string | null;
    pubchem_cid: number | null;
    molecular_formula: string;
    smiles: string;
    properties: Array<{ key: string; value: number | null; unit: string | null }>;
  };
  incidecoder: {
    source_name?: string;
    source_url_or_doi?: string;
    functions?: string[];
    irritancy?: string;
    comedogenicity?: string;
    found?: boolean;
  };
  openfda_otc: Array<{ brand_name: string[]; active_ingredient: string[] }>;
  open_beauty_facts: Array<{ product_name: string; brands: string; url: string }>;
  literature: {
    crossref: Array<{ doi: string; url: string; title: string }>;
    pubmed: Array<{ pmid: string; url: string; title: string }>;
  };
}> {
  const res = await fetch(`${API_BASE}/ingredients/fetch-authoritative?inci=${encodeURIComponent(inci)}`);
  if (!res.ok) {
    throw new Error(`Authoritative lookup failed (${res.status})`);
  }
  return res.json();
}

export async function exportReport(
  format: 'json' | 'xlsx' | 'pdf',
  evaluation: unknown
): Promise<Blob> {
  const res = await fetch(`${API_BASE}/exports/${format}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ evaluation }),
  });
  if (!res.ok) {
    throw new Error(`Export failed (${res.status})`);
  }
  return res.blob();
}
