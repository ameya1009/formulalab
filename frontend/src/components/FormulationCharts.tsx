import type { FormulationEvaluation } from '../types/formulalab';
import { PlotlyChart } from './PlotlyChart';

interface FormulationChartsProps {
  selected: FormulationEvaluation;
  allResults: FormulationEvaluation[];
  darkMode: boolean;
}

export function FormulationCharts({ selected, allResults, darkMode }: FormulationChartsProps) {
  const items = selected.mass_balance.items_per_100g;
  const waterPct = selected.mass_balance.water_qs_pct;
  const oilPct = items
    .filter((i) => i.functional_role === 'emollient')
    .reduce((acc, i) => acc + i.pct_ww, 0);
  const emulPct = items
    .filter((i) => i.functional_role === 'emulsifier')
    .reduce((acc, i) => acc + i.pct_ww, 0);

  const sensoryKeys = Object.keys(selected.rheology.sensory_profile);
  const sensoryVals = sensoryKeys.map((k) => {
    const v = selected.rheology.sensory_profile[k];
    return typeof v === 'number' ? v : 0;
  });

  const shearCurve = selected.rheology.shear_rate_curve;
  const costItems = selected.cost_process.cost_breakdown.filter(
    (c) => typeof c.cost_per_100g === 'number'
  );

  const paretoX = allResults.map((r) =>
    typeof r.cost_process.cost_per_100g === 'number' ? r.cost_process.cost_per_100g : 0
  );
  const paretoY = allResults.map((r) => r.overall_score);

  const reqHlb = typeof selected.emulsion.required_hlb === 'number' ? selected.emulsion.required_hlb : 0;
  const blendHlb = typeof selected.emulsion.blended_hlb === 'number' ? selected.emulsion.blended_hlb : 0;

  // Compatibility Heatmap across active/functional ingredients
  const names = items.map((i) => i.inci_name);
  const zMatrix = names.map((a) =>
    names.map((b) => {
      if (a === b) return 1;
      const issue = selected.compatibility.issues.find(
        (iss) => iss.ingredients.includes(a) && iss.ingredients.includes(b)
      );
      if (!issue) return 1;
      return issue.severity === 'critical' ? -1 : 0;
    })
  );

  // Arrhenius stability curve (if available)
  const arrhenius = selected.stability.arrhenius_curve ?? [];

  // Deterministic sensitivity tornado: % w/w share impact on cost/100g
  const tornadoItems = [...costItems]
    .sort((a, b) => Number(b.cost_per_100g) - Number(a.cost_per_100g))
    .slice(0, 6);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* 1. Ternary Phase Diagram */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          data={[
            {
              type: 'scatterternary',
              mode: 'markers',
              a: [waterPct],
              b: [oilPct],
              c: [emulPct],
              marker: { size: 12, color: '#0ea5e9' },
              name: 'Selected',
            },
          ]}
          layout={{
            title: { text: 'Ternary Phase Diagram (Water / Oil / Emulsifier)', y: 0.96 },
            margin: { t: 60, r: 24, b: 36, l: 24 },
            ternary: {
              sum: 100,
              aaxis: { title: 'Water %' },
              baxis: { title: 'Oil %' },
              caxis: { title: 'Emulsifier %' },
            },
          }}
        />
      </div>

      {/* 2. HLB Balance Chart */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          data={[
            {
              type: 'bar',
              x: ['Required HLB (Oil Phase)', 'Blended HLB (Emulsifiers)'],
              y: [reqHlb, blendHlb],
              marker: { color: ['#6366f1', '#10b981'] },
            },
          ]}
          layout={{ title: { text: 'HLB Balance' }, yaxis: { title: 'HLB', range: [0, 20] } }}
        />
      </div>

      {/* 3. Sensory Profile Radar */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          data={[
            {
              type: 'scatterpolar',
              r: [...sensoryVals, sensoryVals[0] ?? 0],
              theta: [...sensoryKeys, sensoryKeys[0] ?? ''],
              fill: 'toself',
              name: 'Sensory',
            },
          ]}
          layout={{
            title: { text: 'Sensory Profile Radar (0–10)' },
            polar: { radialaxis: { visible: true, range: [0, 10] } },
          }}
        />
      </div>

      {/* 4. Viscosity vs Shear Rate */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          data={[
            {
              type: 'scatter',
              mode: 'lines+markers',
              x: shearCurve.map((p) => p.shear_rate_s),
              y: shearCurve.map((p) => p.viscosity_cp),
              line: { color: '#f59e0b' },
            },
          ]}
          layout={{
            title: { text: 'Viscosity vs Shear Rate (Herschel-Bulkley)' },
            xaxis: { title: 'Shear Rate (s^-1)', type: 'log' },
            yaxis: { title: 'Viscosity (cP)', type: 'log' },
          }}
        />
      </div>

      {/* 5. Cost Breakdown */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          data={[
            {
              type: 'bar',
              orientation: 'h',
              y: costItems.map((c) => c.inci_name),
              x: costItems.map((c) => Number(c.cost_per_100g)),
              marker: { color: '#3b82f6' },
            },
          ]}
          layout={{
            title: { text: 'Cost Breakdown (per 100 g)' },
            xaxis: { title: 'Cost / 100 g' },
            margin: { l: 175, t: 36, r: 20, b: 40 },
          }}
        />
      </div>

      {/* 6. Pareto Front Scatter */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          data={[
            {
              type: 'scatter',
              mode: 'markers',
              x: paretoX,
              y: paretoY,
              marker: {
                size: 10,
                color: allResults.map((r) => (r.feasible ? '#10b981' : '#ef4444')),
              },
              text: allResults.map((_, idx) => `Candidate #${idx + 1}`),
            },
          ]}
          layout={{
            title: { text: 'Candidate Trade-off: Science Score vs Cost/100g' },
            xaxis: { title: 'Cost per 100 g' },
            yaxis: { title: 'Overall Score (0–100)', range: [0, 105] },
          }}
        />
      </div>

      {/* 7. Ingredient Compatibility Heatmap */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <PlotlyChart
          darkMode={darkMode}
          className="h-80 w-full"
          data={[
            {
              type: 'heatmap',
              x: names,
              y: names,
              z: zMatrix,
              zmin: -1,
              zmax: 1,
              colorscale: [
                [0, '#ef4444'],
                [0.5, '#f59e0b'],
                [1, '#10b981'],
              ],
              showscale: false,
            },
          ]}
          layout={{
            title: { text: 'Ingredient Compatibility Matrix' },
            margin: { l: 175, b: 155, t: 36, r: 30 },
          }}
        />
      </div>

      {/* 8. Sensitivity Tornado & Arrhenius Curve */}
      <div className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        {arrhenius.length > 0 ? (
          <PlotlyChart
            darkMode={darkMode}
            data={[
              {
                type: 'scatter',
                mode: 'lines+markers',
                x: arrhenius.map((p) => p.temp_c),
                y: arrhenius.map((p) => p.t90_months),
                line: { color: '#8b5cf6' },
              },
            ]}
            layout={{
              title: { text: 'Arrhenius Shelf-Life vs Temperature' },
              xaxis: { title: 'Temperature (°C)' },
              yaxis: { title: 'Predicted t90 (months)' },
            }}
          />
        ) : (
          <PlotlyChart
            darkMode={darkMode}
            data={[
              {
                type: 'bar',
                orientation: 'h',
                y: tornadoItems.map((i) => i.inci_name),
                x: tornadoItems.map((i) => Number(i.cost_per_100g) * 0.2),
                marker: { color: '#06b6d4' },
                name: '+20% conc',
              },
              {
                type: 'bar',
                orientation: 'h',
                y: tornadoItems.map((i) => i.inci_name),
                x: tornadoItems.map((i) => -Number(i.cost_per_100g) * 0.2),
                marker: { color: '#f43f5e' },
                name: '-20% conc',
              },
            ]}
            layout={{
              title: { text: 'Cost Sensitivity Tornado (±20% Concentration)' },
              barmode: 'relative',
              xaxis: { title: 'Δ Cost per 100 g' },
              margin: { l: 175, t: 36, r: 20, b: 40 },
            }}
          />
        )}
      </div>
    </div>
  );
}
