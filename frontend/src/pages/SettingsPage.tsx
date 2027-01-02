import React, { useEffect, useState } from 'react';
import { Lock, ScanText, ShieldCheck, Sparkles } from 'lucide-react';
import { apiFetch } from '../api';
import { Badge } from '../components/Badge';

export const SettingsPage: React.FC = () => {
  const [info, setInfo] = useState<any>(null);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<any>(null);

  useEffect(() => {
    apiFetch('/settings/info').then(setInfo).catch(() => {});
  }, []);

  const runAiTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await apiFetch('/settings/test-llm', { method: 'POST' });
      setTestResult(res);
    } catch (err: any) {
      setTestResult({ ok: false, message: err.message });
    } finally {
      setTesting(false);
    }
  };

  if (!info) return <div className="p-6 text-base text-slate-500">Loading settings…</div>;

  const isLocalAI = info.ai_providers.llm_provider === 'local';

  return (
    <div className="p-5 lg:p-6 space-y-5 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Check how answers are generated, how files are protected, and system status.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Sparkles className="w-4 h-4 text-slate-500" />
            AI Answer Mode
          </div>
          <div className="text-sm space-y-2.5 text-slate-700">
            <div className="flex justify-between items-center">
              <span className="text-slate-500">Current Mode</span>
              <Badge label={isLocalAI ? 'Built-in Exact Quote Mode' : `Smart AI (${info.ai_providers.llm_provider})`} />
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-500">Groq API Keys</span>
              <Badge
                label={
                  info.ai_providers.groq_keys_count > 0
                    ? `${info.ai_providers.groq_keys_count} Connected (Auto-Rotate)`
                    : 'Not added yet'
                }
                variant={info.ai_providers.groq_keys_count > 0 ? 'healthy' : undefined}
              />
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-500">Gemini API Key</span>
              <Badge label={info.ai_providers.gemini_key_configured ? 'Connected' : 'Not added yet'} />
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-500">OpenAI API Key</span>
              <Badge label={info.ai_providers.openai_key_configured ? 'Connected' : 'Not added yet'} />
            </div>
            <p className="text-xs text-slate-500 pt-1 leading-relaxed">
              {isLocalAI
                ? 'Answers currently quote exact matching lines from your documents. Add GROQ_API_KEY_1, GROQ_API_KEY_2, GROQ_API_KEY_3 in Render Environment for automatic multi-key rotation and ChatGPT-grade answers.'
                : 'Connected to a live AI model for adaptive, conversational answers grounded strictly in your documents.'}
            </p>
            <button
              onClick={runAiTest}
              disabled={testing}
              className="mt-2 px-3.5 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg disabled:opacity-50"
            >
              {testing ? 'Testing AI keys…' : 'Test AI Connection'}
            </button>
            {testResult && (
              <div
                className={`mt-2 p-3 rounded-lg border text-xs space-y-1 ${
                  testResult.ok
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                    : 'bg-rose-50 border-rose-200 text-rose-900'
                }`}
              >
                <div className="font-semibold">{testResult.message}</div>
                {testResult.keys_tested &&
                  testResult.keys_tested.map((k: any) => (
                    <div key={k.slot} className="font-mono text-[11px]">
                      Key {k.slot}: {k.ok ? `OK (${k.latency_ms} ms)` : `FAIL HTTP ${k.status} — ${k.detail}`}
                    </div>
                  ))}
              </div>
            )}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <ScanText className="w-4 h-4 text-slate-500" />
            Scanned Document Reader
          </div>
          <div className="text-sm space-y-2.5 text-slate-700">
            <div className="flex justify-between items-center">
              <span className="text-slate-500">Status</span>
              <Badge label={info.ocr.tesseract_available ? 'Ready' : 'Unavailable'} variant={info.ocr.tesseract_available ? 'healthy' : 'error'} />
            </div>
            <p className="text-xs text-slate-500 pt-1 leading-relaxed">
              Automatically reads text from scanned PDFs, photos, and engineering drawings when normal digital text is missing.
            </p>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3 md:col-span-2">
          <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Lock className="w-4 h-4 text-slate-500" />
            Privacy & Protection
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm text-slate-700">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>Private file storage (no public links)</span>
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>Login required for every page & file</span>
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>Max file size: {info.security.max_upload_size_mb} MB</span>
            </div>
          </div>
        </div>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-900 leading-relaxed">
        <strong>Privacy Note:</strong> In Built-in Mode, your documents never leave this server. If you connect a free third-party AI key, avoid uploading confidential customer files.
      </div>
    </div>
  );
};
