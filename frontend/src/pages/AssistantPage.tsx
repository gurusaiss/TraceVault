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
    const loadIndexed = () => apiFetch<DocumentItem[]>('/documents?status=indexed').then(setDocs).catch(() => {});
    loadIndexed();
    const id = setInterval(loadIndexed, 8000);
    return () => clearInterval(id);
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
          content: `Sorry, something went wrong: ${err.message}`,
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
    return `Page ${c.page_number}`;
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Split-screen Document Viewer OR Conversation History */}
      {activeCitation ? (
        <div className="w-[48%] h-full shrink-0">
          <DocumentViewer citation={activeCitation} onClose={() => setActiveCitation(null)} />
        </div>
      ) : (
        <div className="w-64 bg-white border-r border-slate-200 flex flex-col shrink-0 hidden md:flex">
          <div className="p-3 border-b border-slate-200">
            <button
              onClick={startNewChat}
              className="w-full inline-flex items-center justify-center gap-2 px-3.5 py-2.5 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg"
            >
              <MessageSquarePlus className="w-4 h-4" />
              New Question
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2.5 space-y-1">
            {conversations.length === 0 ? (
              <div className="text-sm text-slate-400 text-center py-6 px-3">Your past questions will appear here.</div>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => openConversation(c.id)}
                  className={`group flex items-center justify-between px-3 py-2.5 rounded-lg text-sm cursor-pointer ${
                    activeConvId === c.id ? 'bg-slate-100 text-slate-900 font-medium' : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <span className="truncate pr-2">{c.title}</span>
                  <button
                    onClick={(e) => deleteConv(c.id, e)}
                    className="opacity-0 group-hover:opacity-100 p-1 hover:text-rose-600"
                    title="Delete"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col min-w-0 bg-slate-50">
        {/* Header */}
        <div className="px-5 py-3 bg-white border-b border-slate-200 flex items-center justify-between gap-3 flex-wrap">
          <div className="flex items-center gap-2.5">
            <Sparkles className="w-5 h-5 text-slate-700" />
            <div>
              <h1 className="text-base font-semibold text-slate-900 leading-tight">Ask AI</h1>
              <p className="text-xs text-slate-500">Click any source card below an answer to view the original page.</p>
            </div>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Filter className="w-4 h-4 text-slate-400" />
            <select
              value={selectedDocType}
              onChange={(e) => setSelectedDocType(e.target.value)}
              className="text-sm px-3 py-1.5 bg-slate-50 border border-slate-300 rounded-lg"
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
              className="text-sm px-3 py-1.5 bg-slate-50 border border-slate-300 rounded-lg max-w-[220px]"
            >
              <option value="">All Files ({docs.length})</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.filename}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-5 space-y-4">
          {messages.length === 0 && (
            <div className="max-w-2xl mx-auto mt-8 text-center space-y-4">
              <div className="w-12 h-12 mx-auto rounded-xl bg-white border border-slate-200 shadow-sm flex items-center justify-center">
                <BookOpen className="w-6 h-6 text-slate-700" />
              </div>
              <h2 className="text-xl font-bold text-slate-900">Ask anything about your documents</h2>
              <p className="text-sm text-slate-500 max-w-md mx-auto">
                Every answer shows where it came from — file name, page, sheet, or slide — so you can verify it yourself.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-left max-w-xl mx-auto pt-2">
                {[
                  'What is the design pressure and flow rate for pump P-101A?',
                  'Which line numbers and instruments appear on PID-001?',
                  'Show the Excel calculation formulas for pump head.',
                  'What was the hydrotest pressure for vessel V-204?',
                ].map((sample) => (
                  <button
                    key={sample}
                    onClick={() => setQuestion(sample)}
                    className="p-3.5 text-sm text-slate-700 bg-white border border-slate-200 hover:border-slate-400 rounded-xl text-left transition-colors shadow-sm"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={`w-full max-w-4xl ${m.role === 'user' ? 'ml-auto' : 'mr-auto'}`}>
              {m.role === 'user' ? (
                <div className="bg-slate-900 text-white px-4 py-3 rounded-2xl rounded-br-sm text-sm shadow-sm w-fit ml-auto max-w-[85%]">
                  {m.content}
                </div>
              ) : (
                <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3.5">
                  {/* Status Row */}
                  <div className="flex items-center justify-between gap-2 flex-wrap border-b border-slate-100 pb-2.5">
                    <div className="flex items-center gap-2 flex-wrap">
                      <ShieldCheck className="w-4 h-4 text-emerald-600" />
                      {m.evidence_status && <Badge label={m.evidence_status} />}
                      {m.structured?.provider_mode && (
                        <span
                          className={`text-xs px-2 py-0.5 rounded-full border font-medium ${
                            m.structured.provider_mode.startsWith('groq:') ||
                            m.structured.provider_mode.startsWith('gemini:') ||
                            m.structured.provider_mode.startsWith('openai:')
                              ? 'bg-violet-50 text-violet-700 border-violet-200'
                              : m.structured.provider_mode.includes('error')
                              ? 'bg-rose-50 text-rose-700 border-rose-200'
                              : 'bg-slate-100 text-slate-600 border-slate-200'
                          }`}
                        >
                          {m.structured.provider_mode.startsWith('groq:')
                            ? 'Smart AI · Groq'
                            : m.structured.provider_mode.startsWith('gemini:')
                            ? 'Smart AI · Gemini'
                            : m.structured.provider_mode.startsWith('openai:')
                            ? 'Smart AI · OpenAI'
                            : m.structured.provider_mode === 'local:fallback-after-llm-error'
                            ? 'AI Error → Exact Quote'
                            : m.structured.provider_mode.startsWith('guardrail:')
                            ? 'Auto-Blocked'
                            : 'Exact Quote Mode'}
                        </span>
                      )}
                      {m.structured?.query_tags_detected && m.structured.query_tags_detected.length > 0 && (
                        <div className="flex items-center gap-1.5 flex-wrap">
                          {m.structured.query_tags_detected.map((t) => (
                            <span
                              key={t}
                              className="text-xs px-2 py-0.5 rounded-full bg-sky-50 text-sky-700 border border-sky-200 font-medium"
                            >
                              {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Answer (render **bold** cleanly with zero raw asterisks) */}
                  <div className="text-[15px] text-slate-800 whitespace-pre-wrap leading-relaxed">
                    {m.content.split(/(\*\*[^*]+\*\*)/g).map((part, idx) =>
                      part.startsWith('**') && part.endsWith('**') ? (
                        <strong key={idx} className="font-semibold text-slate-900">
                          {part.slice(2, -2)}
                        </strong>
                      ) : (
                        <React.Fragment key={idx}>{part}</React.Fragment>
                      )
                    )}
                  </div>

                  {/* Conflicts */}
                  {m.structured?.conflicts_detected && m.structured.conflicts_detected.length > 0 && (
                    <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-sm text-amber-900 space-y-1">
                      <div className="font-semibold flex items-center gap-2">
                        <AlertTriangle className="w-4 h-4" />
                        Different values found across files
                      </div>
                      {m.structured.conflicts_detected.map((c, i) => (
                        <div key={i}>• {c}</div>
                      ))}
                    </div>
                  )}

                  {/* Clickable Sources */}
                  {m.citations && m.citations.length > 0 && (
                    <div className="space-y-2 pt-1">
                      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Sources ({m.citations.length}) — click to open original page
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {m.citations.slice(0, 6).map((c) => {
                          const isSelected = activeCitation?.chunk_id === c.chunk_id;
                          return (
                            <button
                              key={c.chunk_id}
                              onClick={() => setActiveCitation(c)}
                              className={`text-left p-3 rounded-lg border transition-colors ${
                                isSelected
                                  ? 'border-slate-900 bg-slate-50 ring-1 ring-slate-900'
                                  : 'border-slate-200 hover:border-slate-400 bg-white'
                              }`}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <div className="flex items-center gap-2 min-w-0">
                                  <span className="inline-flex items-center justify-center w-5 h-5 rounded bg-slate-900 text-white text-xs font-semibold shrink-0">
                                    {c.citation_id}
                                  </span>
                                  <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                                  <span className="text-sm font-medium text-slate-900 truncate">{c.filename}</span>
                                </div>
                                <span className="text-xs font-medium text-slate-600 shrink-0">
                                  {formatCitationLoc(c)}
                                </span>
                              </div>
                              <p className="text-xs text-slate-600 mt-1.5 line-clamp-2 leading-relaxed">{c.snippet}</p>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Notes */}
                  {m.structured?.limitations && m.structured.limitations.length > 0 && (
                    <div className="text-xs text-slate-500 border-t border-slate-100 pt-2.5 space-y-1">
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
            <div className="max-w-md bg-white border border-slate-200 rounded-xl p-4 text-sm text-slate-600 shadow-sm">
              Searching your documents and checking sources…
            </div>
          )}
          <div ref={endRef} />
        </div>

        {/* Input */}
        <form onSubmit={handleAsk} className="p-3.5 bg-white border-t border-slate-200">
          <div className="max-w-4xl mx-auto flex items-center gap-2.5">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Type your question here…"
              className="flex-1 px-4 py-3 text-sm bg-slate-50 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
            <button
              type="submit"
              disabled={asking || !question.trim()}
              className="inline-flex items-center gap-2 px-5 py-3 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-lg disabled:opacity-40"
            >
              <Send className="w-4 h-4" />
              Send
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
