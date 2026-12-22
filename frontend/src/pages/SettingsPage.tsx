import React, { useEffect, useState } from 'react';
import { Cpu, Database, Lock, ScanText, Search } from 'lucide-react';
import { apiFetch } from '../api';
import { Badge } from '../components/Badge';

export const SettingsPage: React.FC = () => {
  const [info, setInfo] = useState<any>(null);

  useEffect(() => {
    apiFetch('/settings/info').then(setInfo).catch(() => {});
  }, []);

  if (!info) return <div className="p-8 text-sm text-slate-500">Loading configuration...</div>;

  return (
    <div className="p-6 lg:p-8 max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900">Settings & System Health</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Runtime configuration, AI provider modes, retrieval tuning, and security posture. API keys are never exposed to the browser.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Cpu className="w-4 h-4 text-slate-500" />
            AI & Embedding Providers
          </div>
          <div className="text-xs space-y-2 text-slate-700">
            <div className="flex justify-between">
              <span className="text-slate-500">LLM Provider</span>
              <span className="font-mono font-medium">{info.ai_providers.llm_provider}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">LLM Model</span>
              <span className="font-mono">{info.ai_providers.llm_model}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Embedding Provider</span>
              <span className="font-mono font-medium">{info.ai_providers.embedding_provider}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Embedding Model</span>
              <span className="font-mono">{info.ai_providers.embedding_model}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Gemini API Key</span>
              <Badge label={info.ai_providers.gemini_key_configured ? 'CONFIGURED' : 'NOT SET (LOCAL MODE)'} />
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ScanText className="w-4 h-4 text-slate-500" />
            OCR & Document Intelligence
          </div>
          <div className="text-xs space-y-2 text-slate-700">
            <div className="flex justify-between">
              <span className="text-slate-500">OCR Engine</span>
              <span className="font-mono">Tesseract v5.5</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Tesseract Available</span>
              <Badge label={info.ocr.tesseract_available ? 'healthy' : 'error'} />
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">OCR DPI</span>
              <span className="font-mono">{info.ocr.dpi}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Scanned Page Threshold</span>
              <span className="font-mono">&lt; {info.ocr.scanned_page_char_threshold} chars</span>
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Search className="w-4 h-4 text-slate-500" />
            Hybrid Retrieval Tuning
          </div>
          <div className="text-xs space-y-2 text-slate-700">
            <div className="flex justify-between">
              <span className="text-slate-500">Database Backend</span>
              <span className="font-mono">{info.database_backend}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Default Top-K</span>
              <span className="font-mono">{info.retrieval.top_k}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">RRF Smoothing Constant (k)</span>
              <span className="font-mono">{info.retrieval.rrf_k}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Chunk Size / Overlap</span>
              <span className="font-mono">
                {info.retrieval.chunk_size_chars} / {info.retrieval.chunk_overlap_chars} chars
              </span>
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Lock className="w-4 h-4 text-slate-500" />
            Security & Privacy
          </div>
          <div className="text-xs space-y-2 text-slate-700">
            <div className="flex justify-between">
              <span className="text-slate-500">Authentication</span>
              <span className="font-mono">{info.security.auth_mode}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Private Vault Storage</span>
              <Badge label={info.security.private_vault_storage ? 'ENABLED' : 'OFF'} variant="healthy" />
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Public Document URLs</span>
              <Badge label={info.security.public_document_urls ? 'EXPOSED' : 'BLOCKED'} variant="healthy" />
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Max Upload Size</span>
              <span className="font-mono">{info.security.max_upload_size_mb} MB</span>
            </div>
          </div>
        </div>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-xs text-amber-900 flex gap-3 items-start">
        <Database className="w-4 h-4 shrink-0 mt-0.5" />
        <div>
          <div className="font-semibold">Data Privacy Notice</div>
          <p className="mt-0.5 leading-relaxed">{info.security.privacy_notice}</p>
        </div>
      </div>
    </div>
  );
};
