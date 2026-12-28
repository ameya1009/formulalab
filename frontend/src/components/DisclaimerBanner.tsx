import { AlertTriangle } from 'lucide-react';

export function DisclaimerBanner() {
  return (
    <div
      role="alert"
      className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100"
    >
      <div className="mx-auto flex max-w-7xl items-center gap-2">
        <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
        <span>
          <strong>Research Support Only:</strong> FormulaLab predictions do not replace physical
          stability testing, preservative efficacy (challenge) testing, safety assessment by a
          qualified toxicological assessor, or formal regulatory compliance review.
        </span>
      </div>
    </div>
  );
}
