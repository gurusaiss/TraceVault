import React, { useCallback, useEffect, useState } from 'react';
import {
  FileText,
  FolderOpen,
  Info,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  ScanText,
  X,
} from 'lucide-react';
import { apiFetch, formatBytes, formatDocType } from '../api';
import { DocumentItem } from '../types';
import { Badge } from '../components/Badge';

interface LibraryPageProps {
  onInspectDocument: (docId: string) => void;
  userRole: string;
}

export const LibraryPage: React.FC<LibraryPageProps> = ({ onInspectDocument, userRole }) => {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [projectCode, setProjectCode] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadNotice, setUploadNotice] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [metaDoc, setMetaDoc] = useState<DocumentItem | null>(null);

  const canModify = userRole === 'admin' || userRole === 'engineer';

  const loadDocs = useCallback(() => {
    const params = new URLSearchParams();
    if (search.trim()) params.set('q', search.trim());
    if (typeFilter) params.set('document_type', typeFilter);
    apiFetch<DocumentItem[]>(`/documents?${params.toString()}`)
      .then(setDocs)
      .finally(() => setLoading(false));
  }, [search, typeFilter]);

  useEffect(() => {
    loadDocs();
    const id = setInterval(loadDocs, 5000);
    return () => clearInterval(id);
  }, [loadDocs]);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setUploadNotice('');
    try {
      const form = new FormData();
      Array.from(fileList).forEach((f) => form.append('files', f));
      if (projectCode.trim()) form.append('project_code', projectCode.trim());
      const res = await apiFetch<{ accepted: number; duplicates: number; rejected: number; results: any[] }>(
        '/documents/batch-upload',
        { method: 'POST', body: form }
      );
      setUploadNotice(
        `Uploaded: ${res.accepted} queued, ${res.duplicates} duplicate(s) skipped, ${res.rejected} rejected.`
      );
      loadDocs();
    } catch (err: any) {
      setUploadNotice(`Upload error: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleReprocess = async (docId: string) => {
    await apiFetch(`/documents/${docId}/reprocess`, { method: 'POST' });
    loadDocs();
  };

  const handleDelete = async (docId: string, filename: string) => {
    if (!window.confirm(`Permanently delete '${filename}' and remove all indexed chunks?`)) return;
    await apiFetch(`/documents/${docId}`, { method: 'DELETE' });
    loadDocs();
  };

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Document Library</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Upload, validate, classify, and manage heterogeneous engineering documentation.
          </p>
        </div>
        <button
          onClick={loadDocs}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 hover:bg-slate-50 rounded-md"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      {/* Upload Dropzone */}
      {canModify && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            handleFiles(e.dataTransfer.files);
          }}
          className={`border-2 border-dashed rounded-xl p-6 transition-colors ${
            dragActive ? 'border-slate-900 bg-slate-100' : 'border-slate-300 bg-white hover:border-slate-400'
          }`}
        >
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="w-10 h-10 rounded-lg bg-slate-100 flex items-center justify-center shrink-0">
                <Upload className="w-5 h-5 text-slate-700" />
              </div>
              <div>
                <div className="text-sm font-medium text-slate-900">
                  Drag & drop engineering documents for batch ingestion
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  Supports PDF (digital & scanned), DOCX, XLSX/XLSM, PPTX, PNG/JPG/TIFF drawings & P&IDs, CSV, TXT, MD.
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <input
                type="text"
                value={projectCode}
                onChange={(e) => setProjectCode(e.target.value)}
                placeholder="Project code (opt.)"
                className="w-36 px-2.5 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/10"
              />
              <label className="cursor-pointer inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md">
                <Upload className="w-3.5 h-3.5" />
                {uploading ? 'Uploading...' : 'Select Files'}
                <input
                  type="file"
                  multiple
                  disabled={uploading}
                  className="hidden"
                  onChange={(e) => handleFiles(e.target.files)}
                />
              </label>
            </div>
          </div>
          {uploadNotice && (
            <div className="mt-3 px-3 py-2 text-xs rounded-md bg-slate-50 border border-slate-200 text-slate-700">
              {uploadNotice}
            </div>
          )}
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by filename, drawing number, or project code..."
            className="w-full pl-9 pr-3 py-2 text-xs bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900/10"
          />
        </div>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2 text-xs bg-white border border-slate-200 rounded-md focus:outline-none"
        >
          <option value="">All Document Types</option>
          <option value="technical_report">Technical Report</option>
          <option value="specification">Specification</option>
          <option value="calculation_workbook">Calculation Workbook</option>
          <option value="presentation">Presentation</option>
          <option value="pid_drawing">P&ID Drawing</option>
          <option value="pfd_drawing">PFD Drawing</option>
          <option value="engineering_drawing">Engineering Drawing</option>
          <option value="manual">Manual / SOP</option>
        </select>
      </div>

      {/* Table */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5 font-medium">Document</th>
                <th className="px-4 py-2.5 font-medium">Type</th>
                <th className="px-4 py-2.5 font-medium">Pages</th>
                <th className="px-4 py-2.5 font-medium">Chunks / Tables</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
                <th className="px-4 py-2.5 font-medium">Size</th>
                <th className="px-4 py-2.5 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    Loading documents...
                  </td>
                </tr>
              ) : docs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                    No documents found. Upload engineering files above to build your knowledge base.
                  </td>
                </tr>
              ) : (
                docs.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3">
                      <div className="flex items-start gap-2.5">
                        <FileText className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                        <div className="min-w-0">
                          <div className="font-medium text-slate-900 truncate max-w-[300px]">{d.filename}</div>
                          <div className="flex items-center gap-2 mt-0.5 text-[11px] text-slate-500 font-mono">
                            {d.drawing_number && <span>{d.drawing_number}</span>}
                            {d.revision && <span>{d.revision}</span>}
                            {d.project_code && <span>Proj: {d.project_code}</span>}
                            {d.ocr_used && (
                              <span className="inline-flex items-center gap-0.5 text-indigo-600">
                                <ScanText className="w-3 h-3" /> OCR
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{formatDocType(d.document_type)}</td>
                    <td className="px-4 py-3 font-mono text-slate-700">{d.page_count}</td>
                    <td className="px-4 py-3 font-mono text-slate-600">
                      {d.chunk_count} / {d.table_count}
                    </td>
                    <td className="px-4 py-3">
                      <Badge label={d.status} />
                      {d.error_message && (
                        <div className="text-[10px] text-rose-600 mt-1 max-w-[180px] truncate" title={d.error_message}>
                          {d.error_message}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-500">{formatBytes(d.file_size_bytes)}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => setMetaDoc(d)}
                          title="View document metadata"
                          className="p-1.5 rounded hover:bg-slate-200/70 text-slate-600"
                        >
                          <Info className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => onInspectDocument(d.id)}
                          title="Inspect in Source Explorer"
                          className="p-1.5 rounded hover:bg-slate-200/70 text-slate-600"
                        >
                          <FolderOpen className="w-3.5 h-3.5" />
                        </button>
                        {canModify && (
                          <>
                            <button
                              onClick={() => handleReprocess(d.id)}
                              title="Reprocess document"
                              className="p-1.5 rounded hover:bg-slate-200/70 text-slate-600"
                            >
                              <RefreshCw className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => handleDelete(d.id, d.filename)}
                              title="Delete document"
                              className="p-1.5 rounded hover:bg-rose-100 text-rose-600"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Document Metadata Modal */}
      {metaDoc && (
        <div
          className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4"
          onClick={() => setMetaDoc(null)}
        >
          <div
            className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-lg w-full p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3">
              <div className="min-w-0">
                <h3 className="text-sm font-semibold text-slate-900 truncate">{metaDoc.filename}</h3>
                <div className="flex items-center gap-2 mt-1">
                  <Badge label={metaDoc.status} />
                  <span className="text-[11px] font-mono text-slate-500">v{metaDoc.processing_version}</span>
                </div>
              </div>
              <button onClick={() => setMetaDoc(null)} className="p-1 rounded hover:bg-slate-100 text-slate-500">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <div className="text-slate-400">Type</div>
                <div className="font-medium text-slate-800">{formatDocType(metaDoc.document_type)}</div>
              </div>
              <div>
                <div className="text-slate-400">Size</div>
                <div className="font-mono text-slate-800">{formatBytes(metaDoc.file_size_bytes)}</div>
              </div>
              <div>
                <div className="text-slate-400">Pages / Chunks / Tables / Figures</div>
                <div className="font-mono text-slate-800">
                  {metaDoc.page_count} / {metaDoc.chunk_count} / {metaDoc.table_count} / {metaDoc.figure_count}
                </div>
              </div>
              <div>
                <div className="text-slate-400">OCR Status</div>
                <div className="font-mono text-slate-800">
                  {metaDoc.ocr_used
                    ? `${metaDoc.ocr_pages_count} page(s)${metaDoc.avg_ocr_confidence != null ? ` (${Math.round(metaDoc.avg_ocr_confidence * 100)}%)` : ''}`
                    : 'Native text'}
                </div>
              </div>
              {metaDoc.drawing_number && (
                <div>
                  <div className="text-slate-400">Drawing Number</div>
                  <div className="font-mono text-slate-800">{metaDoc.drawing_number}</div>
                </div>
              )}
              {metaDoc.project_code && (
                <div>
                  <div className="text-slate-400">Project Code</div>
                  <div className="font-mono text-slate-800">{metaDoc.project_code}</div>
                </div>
              )}
            </div>
            <div>
              <div className="text-[11px] text-slate-400 mb-1">SHA-256 Content Hash</div>
              <div className="text-[10px] font-mono bg-slate-50 border border-slate-200 rounded px-2 py-1.5 break-all text-slate-600">
                {metaDoc.sha256_hash}
              </div>
            </div>
            {metaDoc.detected_tags_json.length > 0 && (
              <div>
                <div className="text-[11px] text-slate-400 mb-1">
                  Detected Engineering Tags ({metaDoc.detected_tags_json.length})
                </div>
                <div className="flex flex-wrap gap-1 max-h-24 overflow-y-auto">
                  {metaDoc.detected_tags_json.map((t) => (
                    <span key={t} className="text-[10px] font-mono px-1.5 py-0.5 bg-slate-100 rounded text-slate-700">
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            )}
            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                onClick={() => {
                  const id = metaDoc.id;
                  setMetaDoc(null);
                  onInspectDocument(id);
                }}
                className="px-3 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md"
              >
                Open in Source Explorer
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
