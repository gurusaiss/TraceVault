import React, { useEffect, useMemo, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileText,
  Search,
  Table2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { apiFetch, authFileUrl } from '../api';
import { Citation, ExplorerData } from '../types';
import { Badge } from './Badge';

interface DocumentViewerProps {
  citation: Citation;
  onClose: () => void;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({ citation, onClose }) => {
  const [explorer, setExplorer] = useState<ExplorerData | null>(null);
  const [activePage, setActivePage] = useState<number>(citation.page_number || 1);
  const [viewTab, setViewTab] = useState<'original' | 'text' | 'tables'>('original');
  const [zoom, setZoom] = useState<number>(100);
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    setActivePage(citation.page_number || 1);
    setLoading(true);
    apiFetch<ExplorerData>(`/explorer/documents/${citation.document_id}`)
      .then((data) => {
        setExplorer(data);
        const ext = (data.document.file_ext || '').toLowerCase();
        if (['.xlsx', '.xlsm', '.csv'].includes(ext)) {
          setViewTab('tables');
        } else if (['.docx', '.pptx', '.txt', '.md'].includes(ext)) {
          setViewTab('text');
        } else {
          setViewTab('original');
        }
      })
      .catch(() => setExplorer(null))
      .finally(() => setLoading(false));
  }, [citation.document_id, citation.page_number]);

  const ext = (explorer?.document?.file_ext || '').toLowerCase();
  const isPdf = ext === '.pdf';
  const isImage = ['.png', '.jpg', '.jpeg', '.tif', '.tiff'].includes(ext);
  const fileUrl = authFileUrl(`/api/documents/${citation.document_id}/file`) + (isPdf ? `#page=${activePage}` : '');

  const currentPageObj = useMemo(() => {
    if (!explorer) return null;
    return explorer.pages.find((p) => p.page_number === activePage) || explorer.pages[0] || null;
  }, [explorer, activePage]);

  const pageTables = useMemo(() => {
    if (!explorer) return [];
    const matching = explorer.tables.filter((t) => t.page_number === activePage);
    return matching.length > 0 ? matching : explorer.tables;
  }, [explorer, activePage]);

  const renderHighlightedText = (text: string) => {
    if (!text) return <p className="text-sm text-slate-400 italic">No extracted text on this page.</p>;
    const query = (searchTerm.trim() || citation.snippet.slice(0, 48).trim()).toLowerCase();
    if (!query || query.length < 4) {
      return <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">{text}</pre>;
    }
    const idx = text.toLowerCase().indexOf(query);
    if (idx === -1) {
      // Fallback: highlight individual significant terms from snippet
      const terms = Array.from(
        new Set(
          (searchTerm.trim() || citation.snippet)
            .split(/\s+/)
            .filter((w) => w.length >= 4)
            .slice(0, 6)
        )
      );
      if (terms.length === 0) {
        return <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">{text}</pre>;
      }
      const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
      const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
      const parts = text.split(regex);
      return (
        <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">
          {parts.map((part, i) =>
            regex.test(part) ? (
              <mark key={i} className="bg-amber-200/80 text-slate-900 rounded px-0.5">
                {part}
              </mark>
            ) : (
              <React.Fragment key={i}>{part}</React.Fragment>
            )
          )}
        </pre>
      );
    }
    return (
      <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">
        {text.slice(0, idx)}
        <mark className="bg-amber-200 text-slate-900 rounded px-1 ring-1 ring-amber-400">
          {text.slice(idx, idx + query.length)}
        </mark>
        {text.slice(idx + query.length)}
      </pre>
    );
  };

  const totalPages = explorer?.pages?.length || 1;

  return (
    <div className="flex flex-col h-full bg-white border-r border-slate-200">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200 bg-slate-50/70">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-slate-500 shrink-0" />
            <h3 className="text-sm font-semibold text-slate-900 truncate">{citation.filename}</h3>
          </div>
          <div className="flex items-center gap-2 mt-1 flex-wrap">
            <span className="text-xs font-mono text-slate-600">
              {citation.sheet_name
                ? `Sheet: ${citation.sheet_name}${citation.cell_range ? ` (${citation.cell_range})` : ''}`
                : citation.slide_number
                ? `Slide ${citation.slide_number}`
                : `Page ${activePage}`}
            </span>
            {citation.section_heading && (
              <span className="text-xs text-slate-500 truncate max-w-[220px]">· {citation.section_heading}</span>
            )}
            {citation.table_id && <Badge label={`Table ${citation.table_id}`} />}
            {citation.ocr_confidence != null && (
              <Badge label={`OCR ${Math.round(citation.ocr_confidence * 100)}%`} />
            )}
          </div>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <a
            href={fileUrl}
            target="_blank"
            rel="noreferrer"
            title="Open original file in new tab"
            className="p-1.5 rounded-md text-slate-500 hover:text-slate-900 hover:bg-slate-200/70"
          >
            <ExternalLink className="w-4 h-4" />
          </a>
          <button
            onClick={onClose}
            className="p-1.5 rounded-md text-slate-500 hover:text-slate-900 hover:bg-slate-200/70"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Toolbar */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-slate-200 gap-2 flex-wrap">
        <div className="flex items-center bg-slate-100 rounded-md p-0.5 text-xs">
          <button
            onClick={() => setViewTab('original')}
            className={`px-2.5 py-1 rounded font-medium ${
              viewTab === 'original' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Original
          </button>
          <button
            onClick={() => setViewTab('text')}
            className={`px-2.5 py-1 rounded font-medium ${
              viewTab === 'text' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Extracted & Highlight
          </button>
          <button
            onClick={() => setViewTab('tables')}
            className={`px-2.5 py-1 rounded font-medium flex items-center gap-1 ${
              viewTab === 'tables' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Table2 className="w-3 h-3" />
            Tables ({explorer?.tables?.length || 0})
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            disabled={activePage <= 1}
            onClick={() => setActivePage((p) => Math.max(1, p - 1))}
            className="p-1 rounded border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <span className="text-xs font-mono text-slate-700 px-1">
            {activePage} / {totalPages}
          </span>
          <button
            disabled={activePage >= totalPages}
            onClick={() => setActivePage((p) => Math.min(totalPages, p + 1))}
            className="p-1 rounded border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>

          {isImage && (
            <>
              <button
                onClick={() => setZoom((z) => Math.max(50, z - 25))}
                className="p-1 rounded border border-slate-200 text-slate-600 hover:bg-slate-50 ml-1"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="text-xs font-mono text-slate-600 w-10 text-center">{zoom}%</span>
              <button
                onClick={() => setZoom((z) => Math.min(250, z + 25))}
                className="p-1 rounded border border-slate-200 text-slate-600 hover:bg-slate-50"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Cited Snippet Banner */}
      <div className="px-4 py-2.5 bg-amber-50/70 border-b border-amber-200 text-xs">
        <div className="font-semibold text-amber-900 mb-0.5">Cited Source Evidence [Source {citation.citation_id}]</div>
        <p className="text-amber-950/90 line-clamp-3 font-mono text-[11px] leading-relaxed">{citation.snippet}</p>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto bg-slate-100/60">
        {loading ? (
          <div className="flex items-center justify-center h-full text-sm text-slate-500">Loading source document...</div>
        ) : viewTab === 'original' && isPdf ? (
          <iframe key={fileUrl} src={fileUrl} title={citation.filename} className="w-full h-full border-0 bg-white" />
        ) : viewTab === 'original' && isImage ? (
          <div className="p-4 flex justify-center overflow-auto">
            <img
              src={authFileUrl(`/api/documents/${citation.document_id}/file`)}
              alt={citation.filename}
              style={{ width: `${zoom}%`, maxWidth: 'none' }}
              className="rounded border border-slate-300 shadow-sm bg-white"
            />
          </div>
        ) : viewTab === 'tables' ? (
          <div className="p-4 space-y-4">
            {pageTables.length === 0 ? (
              <div className="text-sm text-slate-500 text-center py-8">No structured tables extracted for this document.</div>
            ) : (
              pageTables.map((t) => (
                <div key={t.id} className="bg-white rounded-lg border border-slate-200 overflow-hidden shadow-sm">
                  <div className="px-3 py-2 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                    <div className="text-xs font-semibold text-slate-800">
                      {t.table_ref} · {t.title || `Page ${t.page_number}`}
                    </div>
                    {t.cell_range && <span className="text-[11px] font-mono text-slate-500">{t.cell_range}</span>}
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                        <tr>
                          {t.headers.map((h, i) => (
                            <th key={i} className="px-3 py-2 font-medium whitespace-nowrap border-r border-slate-100 last:border-0">
                              {h || `Col ${i + 1}`}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {t.rows.slice(0, 60).map((row, ri) => (
                          <tr key={ri} className="hover:bg-slate-50">
                            {row.map((cell, ci) => (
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
                    <div className="px-3 py-2 bg-indigo-50/50 border-t border-indigo-100">
                      <div className="text-[11px] font-semibold text-indigo-900 mb-1">Preserved Excel Formulas</div>
                      <div className="grid grid-cols-1 gap-0.5 text-[11px] font-mono text-indigo-800 max-h-28 overflow-auto">
                        {t.formulas.slice(0, 20).map((f, idx) => (
                          <div key={idx}>
                            <span className="font-semibold">{f.cell}</span>: {f.formula} → {f.value}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        ) : (
          <div className="p-4 space-y-3">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Highlight text on this page..."
                className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/10"
              />
            </div>
            <div className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
              {currentPageObj ? renderHighlightedText(currentPageObj.text_content) : null}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
