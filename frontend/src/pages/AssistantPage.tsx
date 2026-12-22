import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  FileText,
  Filter,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { apiFetch } from '../api';
import { ChatMessage, Citation, ConversationItem, DocumentItem } from '../types';
import { Badge } from '../components/Badge';
import { DocumentViewer } from '../components/DocumentViewer';

export const AssistantPage: React.FC = () => {
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('');
  const [selectedDocType, setSelectedDocType] = useState<string>('');
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const loadConversations = () => {
    apiFetch<ConversationItem[]>('/chat/conversations').then(setConversations).catch(() => {});
  };

  useEffect(() => {
    loadConversations();
    apiFetch<DocumentItem[]>('/documents?status=indexed').then(setDocs).catch(() => {});
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, asking]);

  const openConversation = async (convId: string) => {
    setActiveConvId(convId);
    const res = await apiFetch<{ messages: ChatMessage[] }>(`/chat/conversations/${convId}/messages`);
    setMessages(res.messages);
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setActiveCitation(null);
  };

  const deleteConv = async (convId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await apiFetch(`/chat/conversations/${convId}`, { method: 'DELETE' });
    if (activeConvId === convId) startNewChat();
    loadConversations();
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || asking) return;
    setQuestion('');
    setAsking(true);

    const tempUser: ChatMessage = {
      id: `tmp-${Date.now()}`,
      role: 'user',
      content: q,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUser]);

    try {
      const payload: any = {
        question: q,
        conversation_id: activeConvId,
        top_k: 8,
      };
      const filters: Record<string, any> = {};
      if (selectedDocId) filters.document_ids = [selectedDocId];
      if (selectedDocType) filters.document_type = selectedDocType;
      if (Object.keys(filters).length > 0) {
        payload.filters = filters;
      }
      const res = await apiFetch<{ conversation_id: string; message_id: string; structured: any }>('/chat/ask', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: res.message_id,
          role: 'assistant',
          content: res.structured.answer,
          evidence_status: res.structured.evidence_status,
          structured: res.structured,
          citations: res.structured.citations,
          created_at: new Date().toISOString(),
        },
      ]);
      loadConversations();
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: `Error: ${err.message}`,
          evidence_status: 'Not found / insufficient evidence',
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setAsking(false);
    }
  };

  const formatCitationLoc = (c: Citation) => {
    if (c.sheet_name) return `${c.sheet_name}${c.cell_range ? ` (${c.cell_range})` : ''}`;
    if (c.slide_number != null) return `Slide ${c.slide_number}`;
    return `p. ${c.page_number}`;
  };

  return (
    <div className="flex h-[calc(100vh-0px)] overflow-hidden">
      {/* Split-screen Document Viewer OR Conversation Sidebar */}
      {activeCitation ? (
        <div className="w-[48%] h-full shrink-0">
          <DocumentViewer citation={activeCitation} onClose={() => setActiveCitation(null)} />
        </div>
      ) : (
        <div className="w-64 bg-white border-r border-slate-200 flex flex-col shrink-0 hidden md:flex">
          <div className="p-3 border-b border-slate-200">
            <button
              onClick={startNewChat}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md"
            >
              <MessageSquarePlus className="w-3.5 h-3.5" />
              New Technical Query
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {conversations.length === 0 ? (
              <div className="text-xs text-slate-400 text-center py-6 px-3">No previous conversations.</div>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => openConversation(c.id)}
                  className={`group flex items-center justify-between px-2.5 py-2 rounded-md text-xs cursor-pointer ${
                    activeConvId === c.id ? 'bg-slate-100 text-slate-900 font-medium' : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <span className="truncate pr-2">{c.title}</span>
                  <button
                    onClick={(e) => deleteConv(c.id, e)}
                    className="opacity-0 group-hover:opacity-100 p-1 hover:text-rose-600"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col min-w-0 bg-slate-50">
        {/* Top bar */}
        <div className="px-5 py-3 bg-white border-b border-slate-200 flex items-center justify-between gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-slate-700" />
            <h1 className="text-sm font-semibold text-slate-900">AI Engineering Assistant</h1>
            <span className="text-[11px] text-slate-400 hidden sm:inline">
              · Click any citation to inspect the original source side-by-side
            </span>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Filter className="w-3.5 h-3.5 text-slate-400" />
            <select
              value={selectedDocType}
              onChange={(e) => setSelectedDocType(e.target.value)}
              className="text-xs px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-md"
            >
              <option value="">All Types</option>
              <option value="technical_report">Reports</option>
              <option value="specification">Specs</option>
              <option value="calculation_workbook">Excel</option>
              <option value="presentation">Slides</option>
              <option value="pid_drawing">P&IDs</option>
              <option value="engineering_drawing">Drawings</option>
            </select>
            <select
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className="text-xs px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-md max-w-[200px]"
            >
              <option value="">All Docs ({docs.length})</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.filename}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-6 space-y-5">
          {messages.length === 0 && (
            <div className="max-w-2xl mx-auto mt-10 text-center space-y-4">
              <div className="w-11 h-11 mx-auto rounded-xl bg-white border border-slate-200 shadow-sm flex items-center justify-center">
                <BookOpen className="w-5 h-5 text-slate-700" />
              </div>
              <h2 className="text-lg font-semibold text-slate-900">Ask a traceable engineering question</h2>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                Query equipment tags (e.g. P-101A, PSV-401), line numbers, design pressures, Excel formulas,
                presentation summaries, or P&ID references.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-left max-w-xl mx-auto pt-2">
                {[
                  'What is the design pressure and flow rate for pump P-101A?',
                  'Which line numbers and instruments appear on PID-001?',
                  'Summarize the Excel calculation formulas for pump head.',
                  'Are there any conflicting temperature specifications across documents?',
                ].map((sample) => (
                  <button
                    key={sample}
                    onClick={() => setQuestion(sample)}
                    className="p-3 text-xs text-slate-700 bg-white border border-slate-200 hover:border-slate-400 rounded-lg text-left transition-colors"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={`max-w-3xl ${m.role === 'user' ? 'ml-auto' : 'mr-auto'}`}>
              {m.role === 'user' ? (
                <div className="bg-slate-900 text-white px-4 py-2.5 rounded-2xl rounded-br-sm text-sm shadow-sm">
                  {m.content}
                </div>
              ) : (
                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
                  {/* Status Header */}
                  <div className="flex items-center justify-between gap-2 flex-wrap border-b border-slate-100 pb-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <ShieldCheck className="w-4 h-4 text-emerald-600" />
                      {m.evidence_status && <Badge label={m.evidence_status} />}
                      {m.structured?.query_tags_detected && m.structured.query_tags_detected.length > 0 && (
                        <div className="flex items-center gap-1 flex-wrap">
                          {m.structured.query_tags_detected.map((t) => (
                            <span
                              key={t}
                              className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-sky-50 text-sky-700 border border-sky-200"
                            >
                              tag: {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    {m.structured && (
                      <div className="text-[11px] font-mono text-slate-400">
                        {m.structured.provider_mode} · {m.structured.latency_ms} ms
                      </div>
                    )}
                  </div>

                  {/* Answer */}
                  <div className="text-sm text-slate-800 whitespace-pre-wrap leading-relaxed">{m.content}</div>

                  {/* Conflicts */}
                  {m.structured?.conflicts_detected && m.structured.conflicts_detected.length > 0 && (
                    <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                      <div className="font-semibold flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Potential Cross-Document Conflicts Detected
                      </div>
                      {m.structured.conflicts_detected.map((c, i) => (
                        <div key={i}>• {c}</div>
                      ))}
                    </div>
                  )}

                  {/* Clickable Citations */}
                  {m.citations && m.citations.length > 0 && (
                    <div className="space-y-1.5 pt-1">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Verified Source References ({m.citations.length})
                      </div>
                      <div className="grid grid-cols-1 gap-1.5">
                        {m.citations.slice(0, 6).map((c) => {
                          const isSelected = activeCitation?.chunk_id === c.chunk_id;
                          return (
                            <button
                              key={c.chunk_id}
                              onClick={() => setActiveCitation(c)}
                              className={`text-left p-2.5 rounded-lg border transition-colors ${
                                isSelected
                                  ? 'border-slate-900 bg-slate-50'
                                  : 'border-slate-200 hover:border-slate-400 bg-white'
                              }`}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <div className="flex items-center gap-1.5 min-w-0">
                                  <span className="inline-flex items-center justify-center w-5 h-5 rounded bg-slate-900 text-white text-[10px] font-mono shrink-0">
                                    {c.citation_id}
                                  </span>
                                  <FileText className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                                  <span className="text-xs font-medium text-slate-900 truncate">{c.filename}</span>
                                </div>
                                <span className="text-[11px] font-mono text-slate-600 shrink-0">
                                  {formatCitationLoc(c)}
                                </span>
                              </div>
                              <p className="text-[11px] text-slate-600 mt-1 line-clamp-2 font-mono">{c.snippet}</p>
                              <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                                {c.table_id && <Badge label={`Table ${c.table_id}`} />}
                                {c.retrieval_channels.map((ch) => (
                                  <span
                                    key={ch}
                                    className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 font-mono"
                                  >
                                    {ch}
                                  </span>
                                ))}
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Limitations */}
                  {m.structured?.limitations && m.structured.limitations.length > 0 && (
                    <div className="text-[11px] text-slate-500 border-t border-slate-100 pt-2 space-y-0.5">
                      <span className="font-medium text-slate-600">Limitations:</span>
                      {m.structured.limitations.map((lim, i) => (
                        <div key={i}>• {lim}</div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {asking && (
            <div className="max-w-md bg-white border border-slate-200 rounded-xl p-4 text-xs text-slate-500">
              Retrieving hybrid evidence (BM25 + dense vector + tag index), reranking, and validating sources...
            </div>
          )}
          <div ref={endRef} />
        </div>

        {/* Input */}
        <form onSubmit={handleAsk} className="p-4 bg-white border-t border-slate-200">
          <div className="max-w-3xl mx-auto flex items-center gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a technical question about your uploaded engineering documents..."
              className="flex-1 px-4 py-2.5 text-sm bg-slate-50 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
            <button
              type="submit"
              disabled={asking || !question.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg disabled:opacity-40"
            >
              <Send className="w-4 h-4" />
              Ask
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
