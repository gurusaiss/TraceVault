import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FileStack,
  Layers,
  MessageSquare,
  ScanText,
  Table2,
  Upload,
} from 'lucide-react';
import { apiFetch, formatDocType } from '../api';
import { DashboardStats } from '../types';
import { Badge } from '../components/Badge';

const ACTION_LABELS: Record<string, string> = {
  'auth.login': 'Signed in',
  'auth.register': 'Account created',
  'document.upload': 'Uploaded file',
  'document.delete': 'Removed file',
  'document.reprocess': 'Re-read file',
  'chat.ask': 'Asked AI a question',
};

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
    return <div className="p-6 text-base text-slate-500">Loading your overview…</div>;
  }

  const k = stats.kpis;
  const cards = [
    { label: 'Total Documents', value: k.total_documents, icon: FileStack, tone: 'text-slate-900' },
    { label: 'Pages & Slides', value: k.total_pages, icon: Layers, tone: 'text-slate-900' },
    { label: 'Ready to Search', value: k.indexed_documents, icon: CheckCircle2, tone: 'text-emerald-700' },
    { label: 'In Progress', value: k.processing_documents, icon: Activity, tone: 'text-blue-700' },
    { label: 'Needs Attention', value: k.failed_documents, icon: AlertTriangle, tone: k.failed_documents > 0 ? 'text-rose-700' : 'text-slate-400' },
    { label: 'Tables Found', value: k.total_tables, icon: Table2, tone: 'text-slate-900' },
    { label: 'Scanned Pages', value: k.ocr_pages, icon: ScanText, tone: 'text-indigo-700' },
    { label: 'AI Questions Asked', value: k.total_conversations, icon: MessageSquare, tone: 'text-slate-900' },
  ];

  return (
    <div className="p-5 lg:p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Overview of your uploaded engineering documents and search status.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Badge label={stats.kb_status === 'healthy' ? 'All Systems Ready' : stats.kb_status} variant={stats.kb_status} />
          <button
            onClick={() => onNavigate('library')}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 rounded-lg"
          >
            <Upload className="w-4 h-4" />
            Upload Files
          </button>
          <button
            onClick={() => onNavigate('assistant')}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg"
          >
            <MessageSquare className="w-4 h-4" />
            Ask AI
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-600">{c.label}</span>
                <Icon className="w-4 h-4 text-slate-400" />
              </div>
              <div className={`mt-2 text-3xl font-bold tracking-tight ${c.tone}`}>
                {c.value.toLocaleString()}
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Document Types Breakdown */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Document Types</h2>
          <p className="text-sm text-slate-500 mt-0.5">{k.storage_mb} MB total stored</p>
          <div className="mt-4 space-y-3">
            {Object.keys(stats.documents_by_type).length === 0 ? (
              <div className="text-sm text-slate-400 py-4 text-center">No files uploaded yet.</div>
            ) : (
              Object.entries(stats.documents_by_type).map(([type, count]) => {
                const pct = Math.round((count / Math.max(k.total_documents, 1)) * 100);
                return (
                  <div key={type}>
                    <div className="flex justify-between text-sm mb-1">
                      <span className="text-slate-700 font-medium">{formatDocType(type)}</span>
                      <span className="font-semibold text-slate-900">{count}</span>
                    </div>
                    <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-slate-900 rounded-full" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900">Recent Activity</h2>
            <button
              onClick={() => onNavigate('monitor')}
              className="text-sm text-slate-600 hover:text-slate-900 font-medium"
            >
              See all →
            </button>
          </div>
          {stats.recent_activity.length === 0 ? (
            <div className="text-sm text-slate-400 py-6 text-center">No activity yet.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {stats.recent_activity.slice(0, 8).map((a) => (
                <div key={a.id} className="py-2.5 flex items-center justify-between text-sm gap-4">
                  <div className="min-w-0 flex items-center gap-2 flex-wrap">
                    <span className="font-medium text-slate-900">{ACTION_LABELS[a.action] || a.action}</span>
                    {a.detail?.filename && (
                      <span className="text-slate-600 truncate max-w-[300px]">{a.detail.filename}</span>
                    )}
                    {a.detail?.evidence_status && <Badge label={a.detail.evidence_status} />}
                  </div>
                  <span className="text-xs text-slate-400 whitespace-nowrap">
                    {new Date(a.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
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
