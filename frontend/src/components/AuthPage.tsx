import React, { useState } from 'react';
import { ShieldCheck, FileSearch, Lock } from 'lucide-react';
import { apiFetch, setToken } from '../api';
import { User } from '../types';

interface AuthPageProps {
  onAuth: (user: User) => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({ onAuth }) => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('admin@tracevault.local');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const endpoint = mode === 'login' ? '/auth/login' : '/auth/register';
      const body = mode === 'login' ? { email, password } : { email, password, full_name: fullName };
      const res = await apiFetch<{ access_token: string; user: User }>(endpoint, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      setToken(res.access_token);
      onAuth(res.user);
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Left branding panel */}
      <div className="hidden lg:flex lg:w-1/2 bg-slate-900 text-slate-100 p-12 flex-col justify-between">
        <div>
          <div className="flex items-center gap-2.5 text-white font-semibold text-lg tracking-tight">
            <div className="w-8 h-8 rounded-lg bg-white/10 border border-white/20 flex items-center justify-center">
              <FileSearch className="w-4 h-4 text-sky-400" />
            </div>
            TraceVault
          </div>
          <h1 className="mt-16 text-4xl font-semibold tracking-tight leading-tight text-white">
            Traceable Engineering Document Intelligence.
          </h1>
          <p className="mt-4 text-slate-400 text-base leading-relaxed max-w-md">
            Ingest PDFs, Word reports, Excel calculation workbooks, PowerPoint decks, scanned specs, and P&IDs.
            Every technical answer is grounded in verified, clickable source evidence.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-4 text-xs">
          <div className="p-4 rounded-lg bg-white/5 border border-white/10">
            <ShieldCheck className="w-4 h-4 text-emerald-400 mb-2" />
            <div className="font-medium text-white">Zero-Hallucination Guardrails</div>
            <div className="text-slate-400 mt-1">Post-generation source validation & explicit conflict detection.</div>
          </div>
          <div className="p-4 rounded-lg bg-white/5 border border-white/10">
            <Lock className="w-4 h-4 text-sky-400 mb-2" />
            <div className="font-medium text-white">Private Local Vault</div>
            <div className="text-slate-400 mt-1">No public URLs. RBAC auth, audit logs & offline zero-key mode.</div>
          </div>
        </div>
      </div>

      {/* Right form panel */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-sm">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            {mode === 'login' ? 'Sign in to TraceVault' : 'Create an account'}
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            {mode === 'login'
              ? 'Access your private engineering knowledge base.'
              : 'Register as an engineer to upload and query documents.'}
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900"
                  placeholder="Alex Rivera"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Work Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2 text-sm bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900"
                placeholder="name@company.com"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3 py-2 text-sm bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900"
                placeholder="••••••••"
              />
            </div>

            {error && (
              <div className="p-2.5 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-md">{error}</div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2 px-4 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md disabled:opacity-50 transition-colors"
            >
              {loading ? 'Please wait...' : mode === 'login' ? 'Sign in' : 'Create account'}
            </button>
          </form>

          <div className="mt-5 text-center text-xs text-slate-500">
            {mode === 'login' ? (
              <>
                Need an account?{' '}
                <button onClick={() => setMode('register')} className="text-slate-900 font-medium hover:underline">
                  Register
                </button>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <button onClick={() => setMode('login')} className="text-slate-900 font-medium hover:underline">
                  Sign in
                </button>
              </>
            )}
          </div>

          {mode === 'login' && (
            <div className="mt-6 p-3 rounded-md bg-slate-100 border border-slate-200 text-[11px] text-slate-600">
              <div className="font-semibold text-slate-700">Demo Admin Account</div>
              <div className="font-mono mt-0.5">admin@tracevault.local</div>
              <div className="text-slate-500 mt-0.5">Password configured via SEED_ADMIN_PASSWORD (or click Register to create your own account).</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
