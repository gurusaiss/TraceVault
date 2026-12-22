import React, { useEffect, useState } from 'react';
import { FileText, Image as ImageIcon, Layers, Table2, Tag } from 'lucide-react';
import { apiFetch, authFileUrl } from '../api';
import { DocumentItem, ExplorerData } from '../types';
import { Badge } from '../components/Badge';

export const ExplorerPage: React.FC<{ initialDocId?: string | null }> = ({ initialDocId }) => {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>(initialDocId || '');
  const [data, setData] = useState<ExplorerData | null>(null);
  const [tab, setTab] = useState<'pages' | 'tables' | 'figures' | 'chunks'>('pages');

  useEffect(() => {
    apiFetch<DocumentItem[]>('/documents').then((list) => {
      setDocs(list);
      if (!selectedId && list.length > 0) {
        setSelectedId(initialDocId || list[0].id);
      }
    });
  }, [initialDocId]);

  useEffect(() => {
    if (!selectedId) return;
    apiFetch<ExplorerData>(`/explorer/documents/${selectedId}`)
      .then(setData)
      .catch(() => setData(null));
  }, [selectedId]);

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Source Explorer</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Inspect extracted pages, preserved tables, Excel formulas, figures, drawings, and tags.
          </p>
        </div>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="px-3 py-2 text-xs bg-white border border-slate-200 rounded-md min-w-[260px]"
        >
          {docs.length === 0 && <option value="">No documents available</option>}
          {docs.map((d) => (
            <option key={d.id} value={d.id}>
              {d.filename} ({d.status})
            </option>
          ))}
        </select>
      </div>

      {!data ? (
        <div className="bg-white border border-slate-200 rounded-lg p-12 text-center text-sm text-slate-400">
          Select an indexed document to inspect extracted content and metadata.
        </div>
      ) : (
        <>
          {/* Metadata strip */}
          <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-slate-500" />
                <span className="text-sm font-semibold text-slate-900">{data.document.filename}</span>
                <Badge label={data.document.status} />
                {data.document.drawing_number && <Badge label={data.document.drawing_number} />}
                {data.document.revision && <Badge label={data.document.revision} />}
              </div>
              <div className="text-xs font-mono text-slate-500">
                v{data.document.processing_version} · {data.pages.length} pages · {data.tables.length} tables ·{' '}
                {data.figures.length} figures · {data.document.chunk_count} chunks
              </div>
            </div>
            {data.document.detected_tags && data.document.detected_tags.length > 0 && (
              <div className="flex items-center gap-1.5 flex-wrap">
                <Tag className="w-3.5 h-3.5 text-slate-400" />
                {data.document.detected_tags.slice(0, 24).map((t: string) => (
                  <span key={t} className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                    {t}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Tabs */}
          <div className="flex items-center gap-1 border-b border-slate-200">
            {[
              { id: 'pages', label: `Pages (${data.pages.length})`, icon: Layers },
              { id: 'tables', label: `Tables (${data.tables.length})`, icon: Table2 },
              { id: 'figures', label: `Figures / Drawings (${data.figures.length})`, icon: ImageIcon },
              { id: 'chunks', label: `Indexed Chunks (${data.chunks.length})`, icon: FileText },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id as any)}
                  className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-xs font-medium border-b-2 transition-colors ${
                    tab === t.id
                      ? 'border-slate-900 text-slate-900'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {t.label}
                </button>
              );
            })}
          </div>

          {tab === 'pages' && (
            <div className="space-y-3">
              {data.pages.map((p) => (
                <div key={p.id} className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-2">
                    <div className="text-xs font-semibold text-slate-900">
                      {p.label || `Page ${p.page_number}`}
                      {p.section_heading && <span className="text-slate-500 font-normal"> · {p.section_heading}</span>}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge label={p.extraction_method} />
                      {p.ocr_confidence != null && <Badge label={`OCR ${Math.round(p.ocr_confidence * 100)}%`} />}
                    </div>
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-xs text-slate-700 leading-relaxed max-h-72 overflow-y-auto">
                    {p.text_content}
                  </pre>
                </div>
              ))}
            </div>
          )}

          {tab === 'tables' && (
            <div className="space-y-4">
              {data.tables.length === 0 ? (
                <div className="text-xs text-slate-400 text-center py-8">No structured tables extracted.</div>
              ) : (
                data.tables.map((t) => (
                  <div key={t.id} className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
                    <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-900">
                        {t.table_ref} · {t.title || `Page ${t.page_number}`}
                      </span>
                      <span className="text-[11px] font-mono text-slate-500">
                        Page {t.page_number}
                        {t.cell_range ? ` · ${t.cell_range}` : ''}
                      </span>
                    </div>
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs text-left">
                        <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                          <tr>
                            {t.headers.map((h, i) => (
                              <th key={i} className="px-3 py-2 font-medium border-r border-slate-100 last:border-0">
                                {h || `Col ${i + 1}`}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {t.rows.map((r, ri) => (
                            <tr key={ri}>
                              {r.map((cell, ci) => (
                                <td key={ci} className="px-3 py-1.5 font-mono text-[11px] text-slate-700 border-r border-slate-100 last:border-0">
                                  {cell}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {t.formulas.length > 0 && (
                      <div className="px-4 py-2.5 bg-indigo-50/60 border-t border-indigo-100 text-[11px] font-mono text-indigo-900">
                        <div className="font-semibold mb-1">Preserved Formulas ({t.formulas.length})</div>
                        {t.formulas.slice(0, 25).map((f, i) => (
                          <div key={i}>
                            {f.cell}: {f.formula} → {f.value}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'figures' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {data.figures.length === 0 ? (
                <div className="col-span-2 text-xs text-slate-400 text-center py-8">No figures or drawings extracted.</div>
              ) : (
                data.figures.map((f) => (
                  <div key={f.id} className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
                    <div className="p-3 bg-slate-100 flex items-center justify-center max-h-72 overflow-hidden">
                      <img src={authFileUrl(f.image_url)} alt={f.caption || f.figure_ref} className="max-h-64 object-contain rounded" />
                    </div>
                    <div className="p-3 space-y-1.5">
                      <div className="text-xs font-semibold text-slate-900">
                        {f.figure_ref} · Page {f.page_number}
                      </div>
                      {f.caption && <div className="text-[11px] text-slate-600">{f.caption}</div>}
                      {f.detected_tags.length > 0 && (
                        <div className="flex flex-wrap gap-1">
                          {f.detected_tags.slice(0, 12).map((t) => (
                            <span key={t} className="text-[10px] font-mono px-1.5 py-0.5 bg-slate-100 rounded text-slate-700">
                              {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'chunks' && (
            <div className="space-y-2">
              {data.chunks.map((c) => (
                <div key={c.id} className="bg-white border border-slate-200 rounded-lg p-3 shadow-sm">
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 mb-1.5">
                    <span>
                      #{c.chunk_index} · {c.content_type} · p.{c.page_number}
                      {c.table_id ? ` · ${c.table_id}` : ''}
                    </span>
                    <span>{c.extraction_method}</span>
                  </div>
                  <p className="text-xs text-slate-700 whitespace-pre-wrap line-clamp-4">{c.content}</p>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
};
