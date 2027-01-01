import React, { useEffect, useState } from 'react';
import { FileText, Image as ImageIcon, Layers, Table2, Tag } from 'lucide-react';
import { apiFetch, authFileUrl } from '../api';
import { DocumentItem, ExplorerData } from '../types';
import { Badge } from '../components/Badge';

export const ExplorerPage: React.FC<{ initialDocId?: string | null }> = ({ initialDocId }) => {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>(initialDocId || '');
  const [data, setData] = useState<ExplorerData | null>(null);
  const [tab, setTab] = useState<'pages' | 'tables' | 'figures'>('pages');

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
    <div className="p-5 lg:p-6 space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Browse Files</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Read extracted pages, tables, Excel formulas, and drawings from any uploaded file.
          </p>
        </div>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="px-3.5 py-2.5 text-sm bg-white border border-slate-300 rounded-lg min-w-[260px]"
        >
          {docs.length === 0 && <option value="">No files uploaded yet</option>}
          {docs.map((d) => (
            <option key={d.id} value={d.id}>
              {d.filename}
            </option>
          ))}
        </select>
      </div>

      {!data ? (
        <div className="bg-white border border-slate-200 rounded-xl p-12 text-center text-sm text-slate-500">
          Select a file above to inspect its contents.
        </div>
      ) : (
        <>
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2.5 flex-wrap">
                <FileText className="w-5 h-5 text-slate-500" />
                <span className="text-base font-semibold text-slate-900">{data.document.filename}</span>
                <Badge label={data.document.status} />
                {data.document.drawing_number && <Badge label={data.document.drawing_number} />}
                {data.document.revision && <Badge label={data.document.revision} />}
              </div>
              <div className="text-sm text-slate-500">
                {data.pages.length} pages · {data.tables.length} tables · {data.figures.length} images
              </div>
            </div>
            {data.document.detected_tags && data.document.detected_tags.length > 0 && (
              <div className="flex items-center gap-1.5 flex-wrap">
                <Tag className="w-4 h-4 text-slate-400" />
                {data.document.detected_tags.slice(0, 24).map((t: string) => (
                  <span key={t} className="text-xs px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium">
                    {t}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="flex items-center gap-1 border-b border-slate-200">
            {[
              { id: 'pages', label: `Pages (${data.pages.length})`, icon: Layers },
              { id: 'tables', label: `Tables & Sheets (${data.tables.length})`, icon: Table2 },
              { id: 'figures', label: `Images & Drawings (${data.figures.length})`, icon: ImageIcon },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id as any)}
                  className={`inline-flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
                    tab === t.id
                      ? 'border-slate-900 text-slate-900'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {t.label}
                </button>
              );
            })}
          </div>

          {tab === 'pages' && (
            <div className="space-y-3">
              {data.pages.map((p) => (
                <div key={p.id} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-2.5 mb-3">
                    <div className="text-sm font-semibold text-slate-900">
                      {p.label || `Page ${p.page_number}`}
                      {p.section_heading && <span className="text-slate-500 font-normal"> · {p.section_heading}</span>}
                    </div>
                    {p.is_scanned && <Badge label="Scanned text" />}
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-sm text-slate-700 leading-relaxed max-h-80 overflow-y-auto">
                    {p.text_content}
                  </pre>
                </div>
              ))}
            </div>
          )}

          {tab === 'tables' && (
            <div className="space-y-4">
              {data.tables.length === 0 ? (
                <div className="text-sm text-slate-500 text-center py-8">No tables found in this file.</div>
              ) : (
                data.tables.map((t) => (
                  <div key={t.id} className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
                    <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                      <span className="text-sm font-semibold text-slate-900">{t.title || `Table on Page ${t.page_number}`}</span>
                      <span className="text-xs text-slate-500">
                        Page {t.page_number}
                        {t.cell_range ? ` · Range ${t.cell_range}` : ''}
                      </span>
                    </div>
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm text-left">
                        <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                          <tr>
                            {t.headers.map((h, i) => (
                              <th key={i} className="px-3.5 py-2.5 font-semibold border-r border-slate-100 last:border-0">
                                {h || `Column ${i + 1}`}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {t.rows.map((r, ri) => (
                            <tr key={ri}>
                              {r.map((cell, ci) => (
                                <td key={ci} className="px-3.5 py-2 text-slate-700 border-r border-slate-100 last:border-0">
                                  {cell}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {t.formulas.length > 0 && (
                      <div className="px-4 py-3 bg-indigo-50/60 border-t border-indigo-100 text-xs text-indigo-900 space-y-1">
                        <div className="font-semibold">Spreadsheet Formulas Saved ({t.formulas.length})</div>
                        {t.formulas.slice(0, 25).map((f, i) => (
                          <div key={i} className="font-mono">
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
                <div className="col-span-2 text-sm text-slate-500 text-center py-8">No images or drawings found.</div>
              ) : (
                data.figures.map((f) => (
                  <div key={f.id} className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
                    <div className="p-3 bg-slate-100 flex items-center justify-center min-h-[160px] max-h-80 overflow-hidden">
                      <a
                        href={authFileUrl(f.image_url)}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center justify-center w-full"
                        title="Click to open full size"
                      >
                        <img
                          src={authFileUrl(f.image_url)}
                          alt={f.caption || f.figure_ref}
                          className="max-h-72 object-contain rounded bg-white shadow-sm"
                          onError={(e) => {
                            const img = e.currentTarget;
                            img.style.display = 'none';
                            if (img.parentElement && !img.parentElement.querySelector('.img-fallback')) {
                              const div = document.createElement('div');
                              div.className = 'img-fallback text-xs text-slate-500 p-4 text-center';
                              div.textContent = 'Preview unavailable for this image format. Re-read the file in Documents to regenerate PNG previews.';
                              img.parentElement.appendChild(div);
                            }
                          }}
                        />
                      </a>
                    </div>
                    <div className="p-4 space-y-1.5">
                      <div className="text-sm font-semibold text-slate-900">Page {f.page_number}</div>
                      {f.caption && <div className="text-xs text-slate-600">{f.caption}</div>}
                      {f.detected_tags.length > 0 && (
                        <div className="flex flex-wrap gap-1 pt-1">
                          {f.detected_tags.slice(0, 12).map((t) => (
                            <span key={t} className="text-xs px-2 py-0.5 bg-slate-100 rounded text-slate-700 font-medium">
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
        </>
      )}
    </div>
  );
};
