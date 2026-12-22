import React, { useEffect, useState } from 'react';
import {
  Activity,
  FileSearch,
  FolderOpen,
  LayoutDashboard,
  Library,
  LogOut,
  MessageSquare,
  Settings,
} from 'lucide-react';
import { apiFetch, getToken, setToken } from './api';
import { User } from './types';
import { AuthPage } from './components/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { LibraryPage } from './pages/LibraryPage';
import { AssistantPage } from './pages/AssistantPage';
import { ExplorerPage } from './pages/ExplorerPage';
import { MonitorPage } from './pages/MonitorPage';
import { SettingsPage } from './pages/SettingsPage';

type TabId = 'dashboard' | 'library' | 'assistant' | 'explorer' | 'monitor' | 'settings';

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [tab, setTab] = useState<TabId>('dashboard');
  const [explorerDocId, setExplorerDocId] = useState<string | null>(null);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    apiFetch<User>('/auth/me')
      .then(setUser)
      .catch(() => {
        setToken(null);
        setUser(null);
      })
      .finally(() => setCheckingAuth(false));
  }, []);

  if (checkingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Initializing EngDoc IQ...
      </div>
    );
  }

  if (!user) {
    return <AuthPage onAuth={(u) => setUser(u)} />;
  }

  const navItems: Array<{ id: TabId; label: string; icon: any }> = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'library', label: 'Document Library', icon: Library },
    { id: 'assistant', label: 'AI Assistant', icon: MessageSquare },
    { id: 'explorer', label: 'Source Explorer', icon: FolderOpen },
    { id: 'monitor', label: 'Processing Monitor', icon: Activity },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  const handleLogout = () => {
    setToken(null);
    setUser(null);
  };

  const inspectDoc = (docId: string) => {
    setExplorerDocId(docId);
    setTab('explorer');
  };

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-60 bg-white border-r border-slate-200 flex flex-col shrink-0">
        <div className="h-14 px-4 flex items-center gap-2.5 border-b border-slate-200">
          <div className="w-7 h-7 rounded-md bg-slate-900 flex items-center justify-center">
            <FileSearch className="w-4 h-4 text-sky-400" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-900 leading-none">EngDoc IQ</div>
            <div className="text-[10px] text-slate-400 mt-0.5 font-mono">Engineering RAG</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors ${
                  active
                    ? 'bg-slate-900 text-white shadow-sm'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200">
          <div className="flex items-center justify-between px-2 py-1.5">
            <div className="min-w-0">
              <div className="text-xs font-medium text-slate-900 truncate">{user.full_name}</div>
              <div className="text-[10px] text-slate-500 font-mono uppercase">{user.role}</div>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="p-1.5 rounded-md text-slate-400 hover:text-slate-900 hover:bg-slate-100"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto min-w-0">
        {tab === 'dashboard' && <DashboardPage onNavigate={(t) => setTab(t as TabId)} />}
        {tab === 'library' && <LibraryPage onInspectDocument={inspectDoc} userRole={user.role} />}
        {tab === 'assistant' && <AssistantPage />}
        {tab === 'explorer' && <ExplorerPage initialDocId={explorerDocId} />}
        {tab === 'monitor' && <MonitorPage />}
        {tab === 'settings' && <SettingsPage />}
      </main>
    </div>
  );
}
