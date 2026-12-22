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
      const res = await apiFetch<{ accepted: number; duplicates: number; rejected: number }>(
        '/documents/batch-upload',
        { method: 'POST', body: form }
      );
      setUploadNotice(
        `Done: ${res.accepted} file(s) added, ${res.duplicates} already uploaded, ${res.rejected} unsupported.`
      );
      loadDocs();
    } catch (err: any) {
      setUploadNotice(`Could not upload: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleReprocess = async (docId: string) => {
    await apiFetch(`/documents/${docId}/reprocess`, { method: 'POST' });
    loadDocs();
  };

  const handleDelete = async (docId: string, filename: string) => {
    if (!window.confirm(`Remove "${filename}" from TraceVault?`)) return;
    await apiFetch(`/documents/${docId}`, { method: 'DELETE' });
    loadDocs();
  };

  return (
    <div className="p-5 lg:p-6 space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Documents</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Upload PDFs, Word docs, Excel sheets, slides, or drawings to search and ask questions.
          </p>
        </div>
        <button
          onClick={loadDocs}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 rounded-lg"
        >
          <RefreshCw className="w-4 h-4" />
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
          className={`border-2 border-dashed rounded-xl px-5 py-4 transition-colors ${
            dragActive ? 'border-slate-900 bg-slate-100' : 'border-slate-300 bg-white hover:border-slate-400'
          }`}
        >
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-lg bg-slate-100 flex items-center justify-center shrink-0">
                <Upload className="w-5 h-5 text-slate-700" />
              </div>
              <div>
                <div className="text-sm font-semibold text-slate-900">Drop files here or click to upload</div>
                <div className="text-xs text-slate-500 mt-0.5">
                  PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), scanned images & drawings
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2.5 shrink-0">
              <input
                type="text"
                value={projectCode}
                onChange={(e) => setProjectCode(e.target.value)}
                placeholder="Project name (optional)"
                className="w-44 px-3 py-2 text-sm bg-slate-50 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
              <label className="cursor-pointer inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg">
                <Upload className="w-4 h-4" />
                {uploading ? 'Uploading…' : 'Choose Files'}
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
            <div className="mt-3 px-3.5 py-2 text-sm rounded-lg bg-slate-50 border border-slate-200 text-slate-700">
              {uploadNotice}
            </div>
          )}
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by file name, drawing ID, or project…"
            className="w-full pl-10 pr-4 py-2.5 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
          />
        </div>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3.5 py-2.5 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none"
        >
          <option value="">All File Types</option>
          <option value="technical_report">Reports</option>
          <option value="specification">Specifications</option>
          <option value="calculation_workbook">Excel Workbooks</option>
          <option value="presentation">Presentations</option>
          <option value="pid_drawing">P&ID Diagrams</option>
          <option value="pfd_drawing">Process Flow Diagrams</option>
          <option value="engineering_drawing">Drawings & Images</option>
          <option value="manual">Manuals & Guides</option>
        </select>
      </div>

      {/* Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-semibold">File Name</th>
                <th className="px-4 py-3 font-semibold">Type</th>
                <th className="px-4 py-3 font-semibold">Pages</th>
                <th className="px-4 py-3 font-semibold">Tables</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Size</th>
                <th className="px-4 py-3 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    Loading your documents…
                  </td>
                </tr>
              ) : docs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                    No documents yet. Upload files above to get started.
                  </td>
                </tr>
              ) : (
                docs.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3.5">
                      <div className="flex items-start gap-3">
                        <FileText className="w-4 h-4 text-slate-400 mt-1 shrink-0" />
                        <div className="min-w-0">
                          <div className="font-medium text-slate-900 truncate max-w-[340px]">{d.filename}</div>
                          <div className="flex items-center gap-2 mt-0.5 text-xs text-slate-500">
                            {d.drawing_number && <span>{d.drawing_number}</span>}
                            {d.revision && <span>· {d.revision}</span>}
                            {d.project_code && <span>· {d.project_code}</span>}
                            {d.ocr_used && (
                              <span className="inline-flex items-center gap-1 text-indigo-600 font-medium">
                                <ScanText className="w-3.5 h-3.5" /> Scanned text read
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-slate-600">{formatDocType(d.document_type)}</td>
                    <td className="px-4 py-3.5 text-slate-700 font-medium">{d.page_count}</td>
                    <td className="px-4 py-3.5 text-slate-600">{d.table_count}</td>
                    <td className="px-4 py-3.5">
                      <Badge label={d.status} />
                      {d.error_message && (
                        <div className="text-xs text-rose-600 mt-1 max-w-[200px] truncate" title={d.error_message}>
                          {d.error_message}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-slate-500">{formatBytes(d.file_size_bytes)}</td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => setMetaDoc(d)}
                          title="File details"
                          className="p-2 rounded-md hover:bg-slate-200/70 text-slate-600"
                        >
                          <Info className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => onInspectDocument(d.id)}
                          title="Open file"
                          className="p-2 rounded-md hover:bg-slate-200/70 text-slate-600"
                        >
                          <FolderOpen className="w-4 h-4" />
                        </button>
                        {canModify && (
                          <>
                            <button
                              onClick={() => handleReprocess(d.id)}
                              title="Re-read file"
                              className="p-2 rounded-md hover:bg-slate-200/70 text-slate-600"
                            >
                              <RefreshCw className="w-4 h-4" />
                            </button>
                            <button
                              onClick={() => handleDelete(d.id, d.filename)}
                              title="Remove file"
                              className="p-2 rounded-md hover:bg-rose-100 text-rose-600"
                            >
                              <Trash2 className="w-4 h-4" />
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

      {/* File Details Modal */}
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
                <h3 className="text-base font-semibold text-slate-900 truncate">{metaDoc.filename}</h3>
                <div className="flex items-center gap-2 mt-1">
                  <Badge label={metaDoc.status} />
                  <span className="text-xs text-slate-500">Version {metaDoc.processing_version}</span>
                </div>
              </div>
              <button onClick={() => setMetaDoc(null)} className="p-1.5 rounded hover:bg-slate-100 text-slate-500">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3.5 text-sm">
              <div>
                <div className="text-xs text-slate-400">Type</div>
                <div className="font-medium text-slate-800">{formatDocType(metaDoc.document_type)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-400">File Size</div>
                <div className="text-slate-800">{formatBytes(metaDoc.file_size_bytes)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-400">Content Found</div>
                <div className="text-slate-800">
                  {metaDoc.page_count} pages · {metaDoc.table_count} tables · {metaDoc.figure_count} images
                </div>
              </div>
              <div>
                <div className="text-xs text-slate-400">Reading Method</div>
                <div className="text-slate-800">
                  {metaDoc.ocr_used
                    ? `Scanned text (${metaDoc.ocr_pages_count} page${metaDoc.ocr_pages_count > 1 ? 's' : ''})`
                    : 'Direct digital text'}
                </div>
              </div>
              {metaDoc.drawing_number && (
                <div>
                  <div className="text-xs text-slate-400">Drawing Number</div>
                  <div className="font-medium text-slate-800">{metaDoc.drawing_number}</div>
                </div>
              )}
              {metaDoc.project_code && (
                <div>
                  <div className="text-xs text-slate-400">Project</div>
                  <div className="font-medium text-slate-800">{metaDoc.project_code}</div>
                </div>
              )}
            </div>
            {metaDoc.detected_tags_json.length > 0 && (
              <div>
                <div className="text-xs text-slate-400 mb-1.5">
                  Equipment & Codes Found ({metaDoc.detected_tags_json.length})
                </div>
                <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto">
                  {metaDoc.detected_tags_json.map((t) => (
                    <span key={t} className="text-xs px-2 py-0.5 bg-slate-100 rounded-md text-slate-700 font-medium">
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
                className="px-4 py-2 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg"
              >
                Browse File
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
