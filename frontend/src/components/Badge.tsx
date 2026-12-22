import React from 'react';

const STATUS_LABELS: Record<string, string> = {
  indexed: 'Ready',
  completed: 'Done',
  healthy: 'Healthy',
  processing: 'Working…',
  queued: 'Waiting',
  degraded: 'Partial',
  failed: 'Needs Check',
  error: 'Issue',
  'Explicitly documented': 'Confirmed in file',
  'Supported by multiple sources': 'Confirmed in multiple files',
  'Inferred from documented information': 'Based on related notes',
  'Conflicting information': 'Different values found',
  'Not found / insufficient evidence': 'Not found in files',
};

const STATUS_STYLES: Record<string, string> = {
  indexed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  healthy: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  processing: 'bg-blue-50 text-blue-700 border-blue-200',
  queued: 'bg-amber-50 text-amber-700 border-amber-200',
  degraded: 'bg-amber-50 text-amber-700 border-amber-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
  error: 'bg-rose-50 text-rose-700 border-rose-200',
  'Explicitly documented': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'Supported by multiple sources': 'bg-sky-50 text-sky-700 border-sky-200',
  'Inferred from documented information': 'bg-indigo-50 text-indigo-700 border-indigo-200',
  'Conflicting information': 'bg-amber-50 text-amber-800 border-amber-300',
  'Not found / insufficient evidence': 'bg-slate-100 text-slate-700 border-slate-300',
};

export const Badge: React.FC<{ label: string; variant?: string; className?: string }> = ({
  label,
  variant,
  className = '',
}) => {
  const key = variant || label;
  const style = STATUS_STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200';
  const display = STATUS_LABELS[label] || label;
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${style} ${className}`}
    >
      {display}
    </span>
  );
};
