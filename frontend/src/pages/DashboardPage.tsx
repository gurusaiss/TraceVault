import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Database,
  FileStack,
  Layers,
  MessageSquare,
  ScanText,
  Table2,
} from 'lucide-react';
import { apiFetch, formatDocType } from '../api';
import { DashboardStats } from '../types';
import { Badge } from '../components/Badge';

export const DashboardPage: React.FC<{ onNavigate: (tab: string) => void }> = ({ onNavigate }) => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  const load = () => {
    apiFetch<DashboardStats>('/dashboard/stats')
      .then(setStats)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, []);

  if (loading || !stats) {
    return <div className="p-8 text-sm text-slate-500">Loading knowledge base telemetry...</div>;
  }

  const k = stats.kpis;
  const cards = [
    { label: 'Total Documents', value: k.total_documents, icon: FileStack, tone: 'text-slate-900' },
    { label: 'Pages / Slides / Sheets', value: k.total_pages, icon: Layers, tone: 'text-slate-900' },
    { label: 'Indexed Documents', value: k.indexed_documents, icon: CheckCircle2, tone: 'text-emerald-700' },
    { label: 'Processing / Queued', value: k.processing_documents, icon: Activity, tone: 'text-blue-700' },
    { label: 'Failed Documents', value: k.failed_documents, icon: AlertTriangle, tone: k.failed_documents > 0 ? 'text-rose-700' : 'text-slate-400' },
    { label: 'Indexed Chunks', value: k.total_chunks, icon: Database, tone: 'text-slate-900' },
    { label: 'Extracted Tables', value: k.total_tables, icon: Table2, tone: 'text-slate-900' },
    { label: 'OCR Pages Processed', value: k.ocr_pages, icon: ScanText, tone: 'text-indigo-700' },
  ];

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Knowledge Base Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Live ingestion, indexing, OCR, and retrieval readiness metrics.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Knowledge Base Status:</span>
          <Badge label={stats.kb_status.toUpperCase()} variant={stats.kb_status} />
          <button
            onClick={() => onNavigate('assistant')}
            className="ml-2 inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            Ask AI Assistant
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{c.label}</span>
                <Icon className="w-4 h-4 text-slate-400" />
              </div>
              <div className={`mt-2 text-2xl font-semibold tracking-tight font-mono ${c.tone}`}>
                {c.value.toLocaleString()}
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Document Types Breakdown */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Documents by Type</h2>
          <p className="text-xs text-slate-500 mt-0.5">Storage used: {k.storage_mb} MB · Avg ingest: {k.avg_processing_ms} ms</p>
          <div className="mt-4 space-y-2.5">
            {Object.keys(stats.documents_by_type).length === 0 ? (
              <div className="text-xs text-slate-400 py-4 text-center">No documents uploaded yet.</div>
            ) : (
              Object.entries(stats.documents_by_type).map(([type, count]) => {
                const pct = Math.round((count / Math.max(k.total_documents, 1)) * 100);
                return (
                  <div key={type}>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-700 font-medium">{formatDocType(type)}</span>
                      <span className="font-mono text-slate-500">{count}</span>
                    </div>
                    <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-slate-900 rounded-full" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-900">Recent Audit Activity</h2>
            <button onClick={() => onNavigate('monitor')} className="text-xs text-slate-600 hover:text-slate-900 font-medium">
              View Monitor →
            </button>
          </div>
          {stats.recent_activity.length === 0 ? (
            <div className="text-xs text-slate-400 py-6 text-center">No activity logged yet.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {stats.recent_activity.map((a) => (
                <div key={a.id} className="py-2.5 flex items-center justify-between text-xs gap-4">
                  <div className="min-w-0">
                    <span className="font-mono font-medium text-slate-800">{a.action}</span>
                    {a.detail?.filename && (
                      <span className="ml-2 text-slate-600 truncate">{a.detail.filename}</span>
                    )}
                    {a.detail?.evidence_status && (
                      <Badge label={a.detail.evidence_status} className="ml-2" />
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono whitespace-nowrap">
                    {new Date(a.created_at).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
