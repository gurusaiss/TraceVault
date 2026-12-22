import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api';
import { ProcessingJob } from '../types';
import { Badge } from '../components/Badge';

const STAGE_LABELS: Record<string, string> = {
  queued: 'Waiting in queue',
  validating: 'Checking file',
  extracting: 'Reading pages',
  ocr_and_extracting: 'Reading scanned text',
  chunking: 'Organizing sections',
  embedding: 'Preparing search',
  indexing: 'Saving to library',
  completed: 'Finished',
  failed: 'Could not read file',
};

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
    <div className="p-5 lg:p-6 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Activity</h1>
          <p className="text-sm text-slate-500 mt-0.5">Live progress for every uploaded document.</p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 rounded-lg"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      <div className="space-y-3">
        {jobs.length === 0 ? (
          <div className="bg-white border border-slate-200 rounded-xl p-12 text-center text-sm text-slate-500">
            No uploads recorded yet.
          </div>
        ) : (
          jobs.map((j) => (
            <div key={j.id} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <div
                onClick={() => setExpanded(expanded === j.id ? null : j.id)}
                className="flex items-center justify-between gap-4 cursor-pointer flex-wrap"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="text-sm font-semibold text-slate-900 truncate">{j.filename || j.document_id}</span>
                    <Badge label={j.status} />
                    <span className="text-xs text-slate-500">{STAGE_LABELS[j.stage] || j.stage}</span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Pages read: {j.pages_processed} / {j.total_pages || '—'} · Scanned pages: {j.ocr_pages}
                    {j.duration_ms != null && ` · Took ${(j.duration_ms / 1000).toFixed(1)}s`}
                  </div>
                </div>
                <div className="w-44">
                  <div className="flex justify-between text-xs text-slate-600 mb-1">
                    <span>Progress</span>
                    <span className="font-semibold">{j.progress_pct}%</span>
                  </div>
                  <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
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
                <div className="mt-3 p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700">
                  {j.error_message}
                </div>
              )}

              {expanded === j.id && j.log_json.length > 0 && (
                <div className="mt-3 p-3 rounded-lg bg-slate-900 text-slate-100 text-xs space-y-1 max-h-48 overflow-y-auto">
                  {j.log_json.map((entry, idx) => (
                    <div key={idx}>
                      <span className="text-slate-400 mr-2">[{new Date(entry.ts).toLocaleTimeString()}]</span>
                      {entry.msg}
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
