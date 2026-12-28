import katex from 'katex';
import { useMemo } from 'react';

interface LatexBlockProps {
  latex: string;
}

export function LatexBlock({ latex }: LatexBlockProps) {
  const html = useMemo(() => {
    try {
      return katex.renderToString(latex, { throwOnError: false, displayMode: true });
    } catch {
      return latex;
    }
  }, [latex]);

  return (
    <div
      className="overflow-x-auto rounded border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-800 dark:bg-slate-900"
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
