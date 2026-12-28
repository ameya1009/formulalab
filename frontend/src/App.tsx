import { Beaker, Download, FlaskConical, Moon, Play, Plus, ShieldAlert, Sparkles, Sun, Upload } from 'lucide-react';
import { lazy, Suspense, useState } from 'react';
import {
  bulkImportIngredients,
  exportReport,
  fetchAuthoritativeIngredient,
  fetchModelMetrics,
  logLabBatch,
  recommendCreamPlan,
  runBayesianOptimization,
  searchFormulations,
} from './api/client';
import { DisclaimerBanner } from './components/DisclaimerBanner';
import { LatexBlock } from './components/LatexBlock';
import { ProvenanceModal } from './components/ProvenanceModal';
import type { FormulationEvaluation, ProvenanceRecord, RoleCandidateOption } from './types/formulalab';

const FormulationCharts = lazy(() =>
  import('./components/FormulationCharts').then((m) => ({ default: m.FormulationCharts }))
);

const INITIAL_CANDIDATES: Record<string, RoleCandidateOption[]> = {
  humectant: [
    {
      inci_name: 'Glycerin',
      functional_role: 'humectant',
      min_pct: 3.0,
      max_pct: 5.0,
      phase: 'A',
      cost_per_kg: 4.0,
      cas_number: '56-81-5',
      molecular_formula: 'C3H8O3',
      smiles: 'C(C(CO)O)O',
      pubchem_cid: 753,
      properties: { logp: -1.76, ph_min: 3.0, ph_max: 9.0 },
      provenance: {
        id: 'pubchem-753',
        source_name: 'PubChem',
        source_url_or_doi: 'https://pubchem.ncbi.nlm.nih.gov/compound/753',
        retrieved_at: '2026-12-18T00:00:00Z',
        confidence_level: 'high',
        is_user_supplied: false,
      },
    },
  ],
  emollient: [
    {
      inci_name: 'Caprylic/Capric Triglyceride',
      functional_role: 'emollient',
      min_pct: 10.0,
      max_pct: 14.0,
      phase: 'B',
      cost_per_kg: 12.0,
      cas_number: '73398-61-5',
      molecular_formula: 'Mixture (C8-C10 triglycerides)',
      properties: { required_hlb: 11.0, spreading_value: 600.0 },
    },
  ],
  emulsifier: [
    {
      inci_name: 'Polysorbate 60',
      functional_role: 'emulsifier',
      min_pct: 2.5,
      max_pct: 3.5,
      phase: 'B',
      cost_per_kg: 11.0,
      cas_number: '9005-67-8',
      molecular_formula: 'Polymeric ethoxylated sorbitan monostearate',
      properties: { hlb: 14.9 },
    },
  ],
  co_emulsifier: [
    {
      inci_name: 'Glyceryl Stearate',
      functional_role: 'co_emulsifier',
      min_pct: 1.5,
      max_pct: 2.5,
      phase: 'B',
      cost_per_kg: 9.0,
      cas_number: '31566-31-1',
      molecular_formula: 'C21H42O4',
      smiles: 'CCCCCCCCCCCCCCCCCC(=O)OCC(CO)O',
      pubchem_cid: 24699,
      properties: { hlb: 3.8 },
      provenance: {
        id: 'pubchem-24699',
        source_name: 'PubChem',
        source_url_or_doi: 'https://pubchem.ncbi.nlm.nih.gov/compound/24699',
        retrieved_at: '2026-12-18T00:00:00Z',
        confidence_level: 'high',
        is_user_supplied: false,
      },
    },
  ],
  thickener: [
    {
      inci_name: 'Xanthan Gum',
      functional_role: 'thickener',
      min_pct: 0.3,
      max_pct: 0.5,
      phase: 'A',
      cost_per_kg: 18.0,
      cas_number: '11138-66-2',
      molecular_formula: 'Polysaccharide (biopolymer)',
      properties: { consistency_k: 3.2, flow_index_n: 0.35, yield_stress_pa: 4.5 },
    },
  ],
  preservative: [
    {
      inci_name: 'Phenoxyethanol',
      functional_role: 'preservative',
      min_pct: 0.6,
      max_pct: 0.9,
      phase: 'C',
      cost_per_kg: 15.0,
      cas_number: '122-99-6',
      molecular_formula: 'C8H10O2',
      smiles: 'C1=CC=C(C=C1)OCCO',
      pubchem_cid: 31236,
      properties: { logp: 1.16, ph_min: 3.0, ph_max: 10.0 },
      regulatory_rules: [{ region: 'EU', status: 'restricted', max_conc_pct: 1.0 }],
      provenance: {
        id: 'pubchem-31236',
        source_name: 'PubChem',
        source_url_or_doi: 'https://pubchem.ncbi.nlm.nih.gov/compound/31236',
        retrieved_at: '2026-12-18T00:00:00Z',
        confidence_level: 'high',
        is_user_supplied: false,
      },
    },
  ],
};

export function App() {
  const [darkMode, setDarkMode] = useState(false);
  const [activeTab, setActiveTab] = useState<'results' | 'compare' | 'ml_lab'>('results');
  const [productType, setProductType] = useState('cream');
  const [region, setRegion] = useState('EU');
  const [batchSizeG, setBatchSizeG] = useState(1000);
  const [phMin, setPhMin] = useState(5.0);
  const [phMax, setPhMax] = useState(6.0);
  const [candidates, setCandidates] = useState<Record<string, RoleCandidateOption[]>>(INITIAL_CANDIDATES);

  const [newInci, setNewInci] = useState('');
  const [newRole, setNewRole] = useState('active');
  const [newMin, setNewMin] = useState(1.0);
  const [newMax, setNewMax] = useState(3.0);
  const [fetchedEvidence, setFetchedEvidence] = useState<Awaited<
    ReturnType<typeof fetchAuthoritativeIngredient>
  > | null>(null);
  const [fetchingAuth, setFetchingAuth] = useState(false);

  const [results, setResults] = useState<FormulationEvaluation[]>([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [importStatus, setImportStatus] = useState<string | null>(null);
  const [provModal, setProvModal] = useState<{ title: string; prov?: ProvenanceRecord | null } | null>(null);

  // Phase 4 ML / Lab state
  const [boProposals, setBoProposals] = useState<Array<{
    trial_number: number;
    ingredients: Array<{ inci_name: string; role: string; pct_ww: number }>;
    science_score: number;
    cost_per_100g: number;
    feasible: boolean;
    is_pareto_optimal: boolean;
  }>>([]);
  const [labPh, setLabPh] = useState('5.5');
  const [labVisc, setLabVisc] = useState('4200');
  const [labNotes, setLabNotes] = useState('');
  const [labStatus, setLabStatus] = useState<string | null>(null);
  const [modelInfo, setModelInfo] = useState<string | null>(null);

  // Cream / Product brief recommendation state
  const [creamGoal, setCreamGoal] = useState('Hydrating Niacinamide Brightening O/W Cream');
  const [planInfo, setPlanInfo] = useState<{
    template_name: string;
    rationale: string;
    equipment_needed: string[];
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
  } | null>(null);

  const toggleTheme = () => {
    setDarkMode((prev) => {
      const next = !prev;
      document.documentElement.classList.toggle('dark', next);
      return next;
    });
  };

  const handleFetchAndAddIngredient = async () => {
    if (!newInci.trim()) return;
    setFetchingAuth(true);
    setErrorMsg(null);
    try {
      const data = await fetchAuthoritativeIngredient(newInci.trim());
      setFetchedEvidence(data);
      const props: Record<string, number | string> = {};
      for (const p of data.pubchem.properties) {
        if (typeof p.value === 'number') {
          props[p.key] = p.value;
        }
      }
      const item: RoleCandidateOption = {
        inci_name: data.inci_name,
        functional_role: newRole,
        min_pct: newMin,
        max_pct: newMax,
        phase: newRole === 'emollient' || newRole === 'emulsifier' ? 'B' : newRole === 'active' ? 'C' : 'A',
        cost_per_kg: null,
        molecular_formula: data.pubchem.molecular_formula,
        smiles: data.pubchem.smiles,
        pubchem_cid: data.pubchem.pubchem_cid,
        properties: props,
        provenance: data.pubchem.source_url
          ? {
              id: `pubchem-${data.pubchem.pubchem_cid ?? 'live'}`,
              source_name: 'PubChem + INCIDecoder + OpenFDA + OBF',
              source_url_or_doi: data.pubchem.source_url,
              retrieved_at: new Date().toISOString(),
              confidence_level: 'high',
              is_user_supplied: false,
            }
          : null,
      };
      setCandidates((prev) => ({
        ...prev,
        [newRole]: [...(prev[newRole] ?? []), item],
      }));
      setNewInci('');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Authoritative lookup failed.');
    } finally {
      setFetchingAuth(false);
    }
  };

  const handleAddCandidate = () => {
    if (!newInci.trim()) return;
    const item: RoleCandidateOption = {
      inci_name: newInci.trim(),
      functional_role: newRole,
      min_pct: newMin,
      max_pct: newMax,
      phase: newRole === 'emollient' || newRole === 'emulsifier' ? 'B' : newRole === 'active' ? 'C' : 'A',
      cost_per_kg: null,
    };
    setCandidates((prev) => ({
      ...prev,
      [newRole]: [...(prev[newRole] ?? []), item],
    }));
    setNewInci('');
  };

  const handleRecommendCream = async (goalOverride?: string) => {
    const goal = (goalOverride ?? creamGoal).trim();
    if (!goal) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const resp = await recommendCreamPlan({
        goal_text: goal,
        region,
        batch_size_g: batchSizeG,
        target_ph_min: phMin,
        target_ph_max: phMax,
      });
      setCandidates(resp.candidates_by_role);
      setResults([resp.evaluation]);
      setSelectedIdx(0);
      setPlanInfo({
        template_name: resp.template_name,
        rationale: resp.rationale,
        equipment_needed: resp.equipment_needed,
        detailed_steps: resp.detailed_steps,
      });
      setActiveTab('results');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Recommendation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRunSearch = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const resp = await searchFormulations({
        candidates_by_role: candidates,
        region,
        batch_size_g: batchSizeG,
        target_ph_min: phMin,
        target_ph_max: phMax,
      });
      setResults(resp.results);
      setSelectedIdx(0);
      setActiveTab('results');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Search failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRunBO = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const resp = await runBayesianOptimization({
        candidates_by_role: candidates,
        region,
        n_trials: 20,
        target_ph_min: phMin,
        target_ph_max: phMax,
      });
      setBoProposals(resp.proposals);
      setActiveTab('ml_lab');
      const metrics = await fetchModelMetrics();
      setModelInfo(metrics.message ?? `${metrics.models.length} trained surrogate model(s).`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Bayesian optimization failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleLogBatch = async () => {
    try {
      const res = await logLabBatch({
        batch_size_g: batchSizeG,
        measured_ph: labPh ? Number(labPh) : undefined,
        measured_viscosity_cp: labVisc ? Number(labVisc) : undefined,
        stability_notes: labNotes || undefined,
      });
      setLabStatus(`Logged lab batch ${res.id.slice(0, 8)} at ${new Date(res.logged_at).toLocaleTimeString()}`);
    } catch (err) {
      setLabStatus(err instanceof Error ? err.message : 'Failed to log lab batch.');
    }
  };

  const handleBulkUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const summary = await bulkImportIngredients(file);
      setImportStatus(
        `Imported: ${summary.created_ingredients} created, ${summary.updated_ingredients} updated, ${summary.properties_added} properties.`
      );
    } catch (err) {
      setImportStatus(err instanceof Error ? err.message : 'Bulk import failed.');
    }
  };

  const handleExport = async (fmt: 'json' | 'xlsx' | 'pdf') => {
    const selected = results[selectedIdx];
    if (!selected) return;
    const blob = await exportReport(fmt, selected);
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `formulalab-report.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const selected = results[selectedIdx];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <DisclaimerBanner />

      <header className="border-b border-slate-200 bg-white px-4 py-4 sm:px-6 dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <Beaker className="h-6 w-6 shrink-0 text-sky-600 dark:text-sky-400" />
            <div>
              <h1 className="text-lg font-bold tracking-tight">FormulaLab</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Provenance-First Cosmetic Formulation Research Platform
              </p>
            </div>
          </div>
          <nav aria-label="Workspace views" className="flex flex-wrap items-center gap-2">
            {(['results', 'compare', 'ml_lab'] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`min-h-[36px] rounded-lg px-3 py-1.5 text-xs font-medium whitespace-nowrap ${
                  activeTab === tab
                    ? 'bg-sky-600 text-white'
                    : 'border border-slate-200 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800'
                }`}
              >
                {tab === 'results' ? 'Evaluation' : tab === 'compare' ? 'Compare (≤5)' : 'ML & Lab Batches'}
              </button>
            ))}
            <button
              onClick={toggleTheme}
              className="flex min-h-[36px] items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium whitespace-nowrap hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              {darkMode ? 'Light' : 'Dark'}
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-6 p-6 lg:grid-cols-12">
        {/* Left Sidebar: Constraints & Candidates */}
        <section className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-sky-200 bg-sky-50/60 p-4 dark:border-sky-900 dark:bg-sky-950/30">
            <h2 className="mb-2 text-sm font-semibold">Describe Your Specific Cream</h2>
            <p className="mb-2 text-xs text-slate-600 dark:text-slate-300">
              Tell FormulaLab what cream you want to make to get exact materials, equipment, and
              step-by-step instructions.
            </p>
            <input
              value={creamGoal}
              onChange={(e) => setCreamGoal(e.target.value)}
              placeholder="e.g., Niacinamide brightening cream, Salicylic anti-acne gel-cream..."
              className="mb-2 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <div className="mb-2 flex flex-wrap gap-1.5">
              {[
                'Hydrating O/W Cream',
                'Niacinamide Brightening Cream',
                'Rich Barrier Repair Cream',
                'Salicylic Anti-Acne Cream',
              ].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => {
                    setCreamGoal(preset);
                    handleRecommendCream(preset);
                  }}
                  className="rounded border border-sky-300 bg-white px-2 py-0.5 text-[11px] text-sky-700 hover:bg-sky-100 dark:border-sky-800 dark:bg-slate-900 dark:text-sky-300"
                >
                  {preset}
                </button>
              ))}
            </div>
            <button
              onClick={() => handleRecommendCream()}
              disabled={loading}
              className="w-full rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800 disabled:opacity-50"
            >
              Generate Materials & Making Steps
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">Project & Regulatory Constraints</h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <label className="block">
                <span className="text-slate-500">Product Type</span>
                <select
                  value={productType}
                  onChange={(e) => setProductType(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                >
                  <option value="cream">Cream</option>
                  <option value="lotion">Lotion</option>
                  <option value="serum">Serum</option>
                  <option value="gel">Gel</option>
                  <option value="sunscreen">Sunscreen</option>
                  <option value="cleanser">Cleanser</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-500">Region</span>
                <select
                  value={region}
                  onChange={(e) => setRegion(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                >
                  <option value="EU">EU (1223/2009)</option>
                  <option value="US_FDA">US FDA</option>
                  <option value="INDIA_CDSCO_BIS">India CDSCO / BIS</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-500">Batch Size (g)</span>
                <input
                  type="number"
                  value={batchSizeG}
                  onChange={(e) => setBatchSizeG(Number(e.target.value))}
                  className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                />
              </label>
              <div className="grid grid-cols-2 gap-1">
                <label className="block">
                  <span className="text-slate-500">pH Min</span>
                  <input
                    type="number"
                    step="0.1"
                    value={phMin}
                    onChange={(e) => setPhMin(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-500">pH Max</span>
                  <input
                    type="number"
                    step="0.1"
                    value={phMax}
                    onChange={(e) => setPhMax(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                  />
                </label>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Ingredient Candidate Pool</h2>
              <label className="flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                <Upload className="h-3.5 w-3.5" />
                CSV/XLSX
                <input type="file" accept=".csv,.xlsx" onChange={handleBulkUpload} className="hidden" />
              </label>
            </div>
            {importStatus && <p className="mb-2 text-xs text-emerald-600">{importStatus}</p>}

            <div className="mb-3 space-y-2">
              {Object.entries(candidates).map(([role, opts]) => (
                <div key={role} className="rounded border border-slate-200 p-2 text-xs dark:border-slate-800">
                  <div className="font-semibold uppercase text-slate-500 dark:text-slate-400">
                    {role.replace(/_/g, '-')}
                  </div>
                  {opts.map((opt, idx) => (
                    <div key={`${opt.inci_name}-${idx}`} className="mt-1 flex items-center justify-between">
                      <button
                        type="button"
                        onClick={() => setProvModal({ title: opt.inci_name, prov: opt.provenance })}
                        className="text-left font-medium text-sky-600 hover:underline dark:text-sky-400"
                      >
                        {opt.inci_name}
                      </button>
                      <span className="text-slate-500">
                        {opt.min_pct}–{opt.max_pct}%
                      </span>
                    </div>
                  ))}
                </div>
              ))}
            </div>

            <div className="space-y-2 border-t border-slate-200 pt-3 text-xs dark:border-slate-800">
              <div className="grid grid-cols-2 gap-2">
                <input
                  aria-label="INCI Name"
                  placeholder="INCI Name"
                  value={newInci}
                  onChange={(e) => setNewInci(e.target.value)}
                  className="rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                />
                <select
                  aria-label="Ingredient functional role"
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value)}
                  className="rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                >
                  <option value="active">Active</option>
                  <option value="emollient">Emollient</option>
                  <option value="emulsifier">Emulsifier</option>
                  <option value="humectant">Humectant</option>
                  <option value="thickener">Thickener</option>
                  <option value="preservative">Preservative</option>
                  <option value="chelator">Chelator</option>
                </select>
              </div>
              <div className="flex items-center gap-2">
                <input
                  aria-label="Minimum concentration percent"
                  type="number"
                  step="0.1"
                  value={newMin}
                  onChange={(e) => setNewMin(Number(e.target.value))}
                  className="w-20 rounded border border-slate-300 bg-transparent px-2 py-1 dark:border-slate-700"
                />
                <span>to</span>
                <input
                  aria-label="Maximum concentration percent"
                  type="number"
                  step="0.1"
                  value={newMax}
                  onChange={(e) => setNewMax(Number(e.target.value))}
                  className="w-20 rounded border border-slate-300 bg-transparent px-2 py-1 dark:border-slate-700"
                />
                <button
                  onClick={handleAddCandidate}
                  className="ml-auto flex min-h-[32px] items-center gap-1 rounded bg-slate-900 px-2.5 py-1 text-white dark:bg-slate-100 dark:text-slate-900"
                >
                  <Plus className="h-3.5 w-3.5" /> Add
                </button>
              </div>
              <button
                type="button"
                onClick={handleFetchAndAddIngredient}
                disabled={fetchingAuth || !newInci.trim()}
                className="min-h-[36px] w-full rounded border border-emerald-600 px-2.5 py-1.5 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-50 disabled:cursor-not-allowed disabled:border-slate-300 disabled:text-slate-500 dark:text-emerald-300 dark:hover:bg-emerald-950/40 dark:disabled:border-slate-700 dark:disabled:text-slate-400"
              >
                {fetchingAuth
                  ? 'Fetching PubChem / INCIDecoder / FDA...'
                  : 'Fetch from PubChem, INCIDecoder, FDA & Add'}
              </button>
              {fetchedEvidence && (
                <div className="rounded border border-emerald-200 bg-emerald-50/60 p-2 text-[11px] dark:border-emerald-900 dark:bg-emerald-950/30">
                  <div className="font-semibold">
                    Fetched: {fetchedEvidence.inci_name} ({fetchedEvidence.pubchem.molecular_formula})
                  </div>
                  {fetchedEvidence.pubchem.source_url && (
                    <div className="truncate text-sky-700 dark:text-sky-400">
                      PubChem CID {fetchedEvidence.pubchem.pubchem_cid}: {fetchedEvidence.pubchem.source_url}
                    </div>
                  )}
                  {fetchedEvidence.incidecoder.source_url_or_doi && (
                    <div className="truncate text-sky-700 dark:text-sky-400">
                      INCIDecoder: {fetchedEvidence.incidecoder.source_url_or_doi} (
                      {fetchedEvidence.incidecoder.functions?.join(', ') || 'referenced'})
                    </div>
                  )}
                  <div className="text-slate-500">
                    OpenFDA OTC hits: {fetchedEvidence.openfda_otc.length} · OBF products:{' '}
                    {fetchedEvidence.open_beauty_facts.length} · PubMed/Crossref:{' '}
                    {fetchedEvidence.literature.pubmed.length + fetchedEvidence.literature.crossref.length}
                  </div>
                </div>
              )}
            </div>

            <div className="mt-4 grid grid-cols-1 gap-2">
              <button
                onClick={handleRunSearch}
                disabled={loading}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-700 disabled:opacity-50"
              >
                <Play className="h-4 w-4" />
                {loading ? 'Evaluating...' : 'Run Deterministic Search'}
              </button>
              <button
                onClick={handleRunBO}
                disabled={loading}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-sky-600 px-4 py-1.5 text-xs font-semibold text-sky-700 hover:bg-sky-50 disabled:opacity-50 dark:text-sky-300 dark:hover:bg-sky-950/40"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Run Bayesian Optimization (Pareto)
              </button>
            </div>
            {errorMsg && <p className="mt-2 text-xs text-rose-500">{errorMsg}</p>}
          </div>
        </section>

        {/* Right Workspace */}
        <section className="space-y-6 lg:col-span-8">
          {activeTab === 'ml_lab' ? (
            <div className="space-y-6">
              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="mb-3 flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-sky-600" />
                  <h2 className="text-sm font-semibold">Log Real Lab / OEM Batch Result</h2>
                </div>
                <div className="grid grid-cols-3 gap-3 text-xs">
                  <label>
                    <span className="text-slate-500">Measured pH</span>
                    <input
                      type="number"
                      step="0.1"
                      value={labPh}
                      onChange={(e) => setLabPh(e.target.value)}
                      className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                    />
                  </label>
                  <label>
                    <span className="text-slate-500">Viscosity (cP)</span>
                    <input
                      type="number"
                      step="10"
                      value={labVisc}
                      onChange={(e) => setLabVisc(e.target.value)}
                      className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                    />
                  </label>
                  <label>
                    <span className="text-slate-500">Stability Notes</span>
                    <input
                      value={labNotes}
                      onChange={(e) => setLabNotes(e.target.value)}
                      placeholder="e.g. 40C 4wk stable"
                      className="mt-1 w-full rounded border border-slate-300 bg-transparent px-2 py-1.5 dark:border-slate-700"
                    />
                  </label>
                </div>
                <button
                  onClick={handleLogBatch}
                  className="mt-3 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  Save Lab Batch
                </button>
                {labStatus && <p className="mt-2 text-xs text-emerald-600">{labStatus}</p>}
                {modelInfo && <p className="mt-2 text-xs text-slate-500">ML Status: {modelInfo}</p>}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="mb-3 text-sm font-semibold">
                  Bayesian Optimization Pareto Proposals ({boProposals.filter((p) => p.is_pareto_optimal).length} Pareto-optimal)
                </h2>
                {boProposals.length === 0 ? (
                  <p className="text-xs text-slate-500">Click "Run Bayesian Optimization (Pareto)" to propose next experiments.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                        <tr>
                          <th className="py-1.5">Trial</th>
                          <th className="py-1.5">Pareto</th>
                          <th className="py-1.5">Score</th>
                          <th className="py-1.5">Cost/100g</th>
                          <th className="py-1.5">Composition</th>
                        </tr>
                      </thead>
                      <tbody>
                        {boProposals.slice(0, 12).map((p) => (
                          <tr key={p.trial_number} className="border-b border-slate-100 dark:border-slate-800/60">
                            <td className="py-1.5">#{p.trial_number}</td>
                            <td className="py-1.5">{p.is_pareto_optimal ? 'YES' : '—'}</td>
                            <td className="py-1.5">{p.science_score}</td>
                            <td className="py-1.5">{p.cost_per_100g}</td>
                            <td className="py-1.5 text-slate-500">
                              {p.ingredients.map((i) => `${i.inci_name} ${i.pct_ww}%`).join(', ')}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          ) : activeTab === 'compare' ? (
            <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">Side-by-Side Comparison (Top {Math.min(5, results.length)})</h2>
              {results.length === 0 ? (
                <p className="text-xs text-slate-500">Run a search first to compare up to 5 formulations.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                      <tr>
                        <th className="py-1.5">Metric</th>
                        {results.slice(0, 5).map((_, idx) => (
                          <th key={idx} className="py-1.5">Candidate #{idx + 1}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      <tr className="border-b border-slate-100 dark:border-slate-800/60">
                        <td className="py-1.5 font-medium">Feasible</td>
                        {results.slice(0, 5).map((r, i) => <td key={i} className="py-1.5">{r.feasible ? 'Yes' : 'No'}</td>)}
                      </tr>
                      <tr className="border-b border-slate-100 dark:border-slate-800/60">
                        <td className="py-1.5 font-medium">Overall Score</td>
                        {results.slice(0, 5).map((r, i) => <td key={i} className="py-1.5">{r.overall_score}/100</td>)}
                      </tr>
                      <tr className="border-b border-slate-100 dark:border-slate-800/60">
                        <td className="py-1.5 font-medium">HLB Match</td>
                        {results.slice(0, 5).map((r, i) => <td key={i} className="py-1.5">{String(r.emulsion.hlb_match_score)}</td>)}
                      </tr>
                      <tr className="border-b border-slate-100 dark:border-slate-800/60">
                        <td className="py-1.5 font-medium">Viscosity (10 s⁻¹)</td>
                        {results.slice(0, 5).map((r, i) => <td key={i} className="py-1.5">{String(r.rheology.viscosity_at_10s_cp)} cP</td>)}
                      </tr>
                      <tr>
                        <td className="py-1.5 font-medium">Cost / 100g</td>
                        {results.slice(0, 5).map((r, i) => <td key={i} className="py-1.5">{String(r.cost_process.cost_per_100g)}</td>)}
                      </tr>
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : !selected ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-900">
              Configure your constraints and candidate pool, then click{' '}
              <strong>Run Deterministic Search</strong> to evaluate formulations with auditable
              equations and sourced evidence.
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex flex-wrap items-center gap-3">
                  {results.length > 1 && (
                    <select
                      value={selectedIdx}
                      onChange={(e) => setSelectedIdx(Number(e.target.value))}
                      className="rounded border border-slate-300 bg-transparent px-2 py-1 text-xs dark:border-slate-700"
                    >
                      {results.map((r, i) => (
                        <option key={i} value={i}>
                          Candidate #{i + 1} ({r.overall_score}/100)
                        </option>
                      ))}
                    </select>
                  )}
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      selected.feasible
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                        : 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                    }`}
                  >
                    {selected.feasible ? 'FEASIBLE' : 'INFEASIBLE'}
                  </span>
                  <span className="text-sm font-semibold">
                    Score: {selected.overall_score}/100
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-800">
                    Cold-Start Mode (Science Engine Only)
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {(['json', 'xlsx', 'pdf'] as const).map((fmt) => (
                    <button
                      key={fmt}
                      onClick={() => handleExport(fmt)}
                      className="flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs uppercase hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" /> {fmt}
                    </button>
                  ))}
                </div>
              </div>

              {/* Formula Table & INCI Declaration */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-2 text-sm font-semibold">Formula & Batch Weights</h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                      <tr>
                        <th className="py-1.5">Phase</th>
                        <th className="py-1.5">INCI Name</th>
                        <th className="py-1.5">Formula</th>
                        <th className="py-1.5">CAS / SMILES</th>
                        <th className="py-1.5">Role</th>
                        <th className="py-1.5 text-right">% w/w</th>
                        <th className="py-1.5 text-right">Batch (g)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selected.mass_balance.items_per_batch.map((row) => (
                        <tr key={row.inci_name} className="border-b border-slate-100 dark:border-slate-800/60">
                          <td className="py-1.5 font-mono">{row.phase}</td>
                          <td className="py-1.5 font-medium">{row.inci_name}</td>
                          <td className="py-1.5 font-mono text-[11px]">{row.molecular_formula ?? 'UNKNOWN'}</td>
                          <td className="py-1.5 font-mono text-[11px] text-slate-500">
                            {row.cas_number ?? 'UNKNOWN'}
                            {row.smiles && row.smiles !== 'UNKNOWN' ? ` · ${row.smiles}` : ''}
                          </td>
                          <td className="py-1.5 text-slate-500">{row.functional_role}</td>
                          <td className="py-1.5 text-right">{row.pct_ww.toFixed(2)}%</td>
                          <td className="py-1.5 text-right">{row.grams_per_batch.toFixed(2)} g</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-3 text-xs text-slate-500">
                  <strong>INCI Declaration:</strong> {selected.mass_balance.inci_declaration.join(', ')}
                </p>
              </div>

              {/* Detailed Materials, Equipment & Making Steps (when a specific cream is requested) */}
              {planInfo && (
                <div className="rounded-xl border border-sky-200 bg-white p-4 text-xs dark:border-sky-900 dark:bg-slate-900">
                  <h3 className="mb-1 text-sm font-semibold text-sky-700 dark:text-sky-300">
                    Making Guide: {planInfo.template_name}
                  </h3>
                  <p className="mb-3 text-slate-600 dark:text-slate-300">{planInfo.rationale}</p>

                  <div className="mb-4">
                    <h4 className="mb-1.5 font-semibold uppercase tracking-wide text-slate-500">
                      Equipment & Lab Materials Needed
                    </h4>
                    <ul className="list-disc space-y-1 pl-4">
                      {planInfo.equipment_needed.map((eq, i) => (
                        <li key={i}>{eq}</li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <h4 className="mb-2 font-semibold uppercase tracking-wide text-slate-500">
                      Step-by-Step Making Procedure ({batchSizeG} g batch)
                    </h4>
                    <div className="space-y-2">
                      {planInfo.detailed_steps.map((st) => (
                        <div
                          key={st.step}
                          className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                            <span>
                              Step {st.step}: {st.title} (Phase {st.phase})
                            </span>
                            <span className="text-[11px] text-sky-600 dark:text-sky-400">
                              {st.temperature_c} · {st.mixing}
                            </span>
                          </div>
                          <div className="mt-1 text-[11px] text-slate-500">
                            <strong>Materials:</strong> {st.materials}
                          </div>
                          <p className="mt-1">{st.instruction}</p>
                          <div className="mt-1 text-[11px] text-emerald-700 dark:text-emerald-400">
                            <strong>QC Check:</strong> {st.qc_check}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* Safety, Compatibility & Process Guidance */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                  <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold">
                    <ShieldAlert className="h-4 w-4 text-amber-500" />
                    Pros, Cons & Regulatory ({selected.safety_regulatory.region})
                  </h3>
                  <ul className="mb-2 list-disc space-y-1 pl-4 text-emerald-700 dark:text-emerald-400">
                    {selected.pros.map((p, i) => <li key={i}>{p}</li>)}
                  </ul>
                  <ul className="list-disc space-y-1 pl-4 text-rose-600 dark:text-rose-400">
                    {selected.cons.map((c, i) => <li key={i}>{c}</li>)}
                  </ul>
                  {selected.safety_regulatory.allergen_declarations.length > 0 && (
                    <p className="mt-2 text-amber-600">
                      <strong>EU 26 Allergens:</strong> {selected.safety_regulatory.allergen_declarations.join('; ')}
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                  <h3 className="mb-2 text-sm font-semibold">Process & Homogenization Guidance</h3>
                  <ol className="space-y-2">
                    {selected.cost_process.process_steps.map((st, i) => (
                      <li key={i} className="rounded border border-slate-100 p-2 dark:border-slate-800">
                        <div className="font-semibold">
                          Phase {st.phase} ({st.temperature_c} °C)
                        </div>
                        <div className="text-slate-500">{st.guidance}</div>
                      </li>
                    ))}
                  </ol>
                </div>
              </div>

              {/* Interactive Visualizations */}
              <Suspense
                fallback={
                  <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                    Loading interactive charts…
                  </div>
                }
              >
                <FormulationCharts selected={selected} allResults={results} darkMode={darkMode} />
              </Suspense>

              {/* Auditable LaTeX Equations */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-3 text-sm font-semibold">Auditable Equations (Substituted)</h3>
                <div className="space-y-2">
                  {selected.all_equations_latex.map((eq, i) => (
                    <LatexBlock key={i} latex={eq} />
                  ))}
                </div>
              </div>
            </>
          )}
        </section>
      </main>

      {provModal && (
        <ProvenanceModal
          title={provModal.title}
          provenance={provModal.prov}
          onClose={() => setProvModal(null)}
        />
      )}
    </div>
  );
}

export default App;
