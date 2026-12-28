import Plotly from 'plotly.js-dist-min';
import { useEffect, useRef } from 'react';

interface PlotlyChartProps {
  data: Array<Record<string, unknown>>;
  layout: Record<string, unknown>;
  darkMode: boolean;
  className?: string;
}

export function PlotlyChart({ data, layout, darkMode, className = 'h-72 w-full' }: PlotlyChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const themedLayout: Record<string, unknown> = {
      autosize: true,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      font: { color: darkMode ? '#e2e8f0' : '#1e293b', size: 11 },
      margin: { t: 36, r: 20, b: 40, l: 48 },
      ...layout,
    };

    Plotly.react(el, data, themedLayout, { responsive: true, displayModeBar: false });
    return () => {
      Plotly.purge(el);
    };
  }, [data, layout, darkMode]);

  return <div ref={containerRef} className={className} />;
}
