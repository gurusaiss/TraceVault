import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api';
import { ProcessingJob } from '../types';
import { Badge } from '../components/Badge';

export const MonitorPage: React.FC = () => {
  const [jobs, setJobs] = useState<ProcessingJob[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);

  const load = () => {
    apiFetch<ProcessingJob[]>('/jobs').then(setJobs).catch(() => {});
  };

  useEffect(() => {
    load();
    const id = setInterval(load, 3000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Processing Monitor</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Track ingestion stages: validation → extraction → OCR → chunking → embedding → indexing.
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 hover:bg-slate-50 rounded-md"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      <div className="space-y-3">
        {jobs.length === 0 ? (
          <div className="bg-white border border-slate-200 rounded-lg p-12 text-center text-sm text-slate-400">
            No ingestion jobs recorded yet.
          </div>
        ) : (
          jobs.map((j) => (
            <div key={j.id} className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
              <div
                onClick={() => setExpanded(expanded === j.id ? null : j.id)}
                className="flex items-center justify-between gap-4 cursor-pointer flex-wrap"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900 truncate">{j.filename || j.document_id}</span>
                    <Badge label={j.status} />
                    <span className="text-xs font-mono text-slate-500">stage: {j.stage}</span>
                  </div>
                  <div className="text-[11px] text-slate-500 font-mono mt-1">
                    Pages: {j.pages_processed}/{j.total_pages || '?'} · OCR pages: {j.ocr_pages} · Duration:{' '}
                    {j.duration_ms != null ? `${j.duration_ms} ms` : 'running...'}
                  </div>
                </div>
                <div className="w-40">
                  <div className="flex justify-between text-[11px] font-mono text-slate-600 mb-1">
                    <span>Progress</span>
                    <span>{j.progress_pct}%</span>
                  </div>
                  <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${
                        j.status === 'failed' ? 'bg-rose-500' : j.status === 'completed' ? 'bg-emerald-500' : 'bg-blue-500'
                      }`}
                      style={{ width: `${j.progress_pct}%` }}
                    />
                  </div>
                </div>
              </div>

              {j.error_message && (
                <div className="mt-2 p-2.5 rounded bg-rose-50 border border-rose-200 text-xs text-rose-700 font-mono">
                  {j.error_message}
                </div>
              )}

              {expanded === j.id && j.log_json.length > 0 && (
                <div className="mt-3 p-3 rounded bg-slate-900 text-slate-100 text-[11px] font-mono space-y-1 max-h-48 overflow-y-auto">
                  {j.log_json.map((entry, idx) => (
                    <div key={idx}>
                      <span className="text-slate-400">[{new Date(entry.ts).toLocaleTimeString()}]</span> {entry.msg}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};
