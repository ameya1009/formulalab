import { ExternalLink, X } from 'lucide-react';
import type { ProvenanceRecord } from '../types/formulalab';

interface ProvenanceModalProps {
  title: string;
  provenance: ProvenanceRecord | null | undefined;
  onClose: () => void;
}

export function ProvenanceModal({ title, provenance, onClose }: ProvenanceModalProps) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Provenance: ${title}`}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-5 shadow-xl dark:border-slate-700 dark:bg-slate-900">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-semibold">Provenance: {title}</h3>
          <button
            onClick={onClose}
            aria-label="Close provenance modal"
            className="flex h-10 w-10 items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {provenance ? (
          <dl className="space-y-2 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Source Name</dt>
              <dd className="font-medium">{provenance.source_name}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Source URL / DOI</dt>
              <dd className="flex items-center gap-1 break-all text-sky-600 dark:text-sky-400">
                {provenance.source_url_or_doi.startsWith('http') ? (
                  <a
                    href={provenance.source_url_or_doi}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 hover:underline"
                  >
                    <span>{provenance.source_url_or_doi}</span>
                    <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                  </a>
                ) : (
                  <span>{provenance.source_url_or_doi}</span>
                )}
              </dd>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <dt className="text-xs text-slate-500">Confidence Level</dt>
                <dd className="font-medium uppercase">{provenance.confidence_level}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Origin</dt>
                <dd className="font-medium">
                  {provenance.is_user_supplied ? 'User-Supplied' : 'Authoritative Fetched'}
                </dd>
              </div>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Retrieved At</dt>
              <dd>{new Date(provenance.retrieved_at).toLocaleString()}</dd>
            </div>
          </dl>
        ) : (
          <p className="text-sm text-slate-600 dark:text-slate-300">
            No authoritative provenance record attached (value is <code>UNKNOWN</code> or
            candidate-level user input).
          </p>
        )}
      </div>
    </div>
  );
}
