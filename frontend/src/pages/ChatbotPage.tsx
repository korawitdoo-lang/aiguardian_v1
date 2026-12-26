import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Bot,
  CheckSquare,
  Cpu,
  Database,
  Globe,
  Lock,
  MessageSquare,
  Plus,
  Send,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';

interface ChatMessage {
  id: string;
  sender: 'user' | 'assistant';
  content: string;
  agent?: string;
  tools?: string[];
  approvalId?: string;
  dataSource?: string;
  externalApiCalled?: boolean;
  linkTo?: string;
  time: string;
}

interface SessionItem {
  session_uuid: string;
  title: string;
  updated_at: string;
}

const WELCOME_MSG: ChatMessage = {
  id: 'welcome',
  sender: 'assistant',
  agent: 'ai_orchestrator',
  dataSource: 'internal_db',
  externalApiCalled: false,
  content:
    'สวัสดีครับ ผมคือ STD AI GUARDIAN Copilot\n' +
    'ค่าเริ่มต้นของระบบถูกตั้งเป็น "โหมดข้อมูลภายในเท่านั้น" — คำถามเกี่ยวกับข้อมูลระบบ (Tickets, Assets/QR, Approvals, Security, Users, Audit, Reports) และคู่มือ KB จะดึงจากฐานข้อมูลและคลังคู่มือในระบบจริงเท่านั้น โดยไม่ส่งข้อมูลไปยัง API ภายนอกครับ',
  tools: ['guardrail.prompt_check'],
  time: new Date().toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' }),
};

const QUICK_PROMPTS = [
  { label: 'สรุปภาพรวมระบบ', prompt: 'สรุปภาพรวมระบบวันนี้' },
  { label: 'คำขอรออนุมัติ', prompt: 'มีคำขอรออนุมัติอะไรบ้าง' },
  { label: 'รายการ Tickets', prompt: 'ดูรายการ ticket ทั้งหมด' },
  { label: 'ทรัพย์สิน IT', prompt: 'ดูรายการทรัพย์สิน IT ทั้งหมด' },
  { label: 'Security Events', prompt: 'ช่วยวิเคราะห์ security event ล่าสุด' },
  { label: 'Scan Scopes', prompt: 'ดู authorized scan scope' },
  { label: 'รายชื่อผู้ใช้', prompt: 'ดูรายชื่อผู้ใช้ทั้งหมด' },
  { label: 'บทบาท / RBAC', prompt: 'สรุปบทบาทและสิทธิ์ในระบบ' },
  { label: 'ตรวจ Audit Chain', prompt: 'ตรวจสอบ audit hash chain' },
  { label: 'ประวัติ Agent', prompt: 'ดูประวัติ agent ล่าสุด' },
  { label: 'สรุปรายงาน', prompt: 'สรุปรายงานทั้งหมด' },
  { label: 'รายการคู่มือทั้งหมด', prompt: 'รายการคู่มือทั้งหมด' },
];

function SourceBadge({ dataSource, externalCalled }: { dataSource?: string; externalCalled?: boolean }) {
  if (!dataSource) return null;
  if (dataSource === 'internal_kb') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-cyanBrand/15 px-2 py-0.5 text-[10px] font-semibold text-cyanBrand-dark dark:text-cyanBrand">
        <BookOpen className="h-3 w-3" /> คลังคู่มือภายใน
      </span>
    );
  }
  if (dataSource === 'external_general_api') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-warningBrand/20 px-2 py-0.5 text-[10px] font-semibold text-amber-800 dark:text-warningBrand">
        <Globe className="h-3 w-3" /> {externalCalled ? 'API ภายนอก (คำถามทั่วไป)' : 'โหมดคำถามทั่วไป (ยังไม่ใส่ Key)'}
      </span>
    );
  }
  if (dataSource === 'not_found_internal') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:bg-slate-700 dark:text-slate-200">
        <Lock className="h-3 w-3" /> ไม่พบในระบบ (ไม่เรียก API ภายนอก)
      </span>
    );
  }
  if (dataSource === 'internal_guardrail') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-dangerBrand/15 px-2 py-0.5 text-[10px] font-semibold text-dangerBrand">
        <ShieldCheck className="h-3 w-3" /> Guardrail Blocked
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-emeraldBrand/15 px-2 py-0.5 text-[10px] font-semibold text-emeraldBrand">
      <Database className="h-3 w-3" /> ข้อมูลจริงในระบบ
    </span>
  );
}

export const ChatbotPage: React.FC = () => {
  const navigate = useNavigate();
  const { backendConnected } = useAuth();
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [activeSession, setActiveSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MSG]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [allowExternalGeneral, setAllowExternalGeneral] = useState(false);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const loadSessions = async () => {
    if (!backendConnected) return;
    try {
      const list = await api.listChatSessions();
      setSessions(list);
    } catch {
      // ignore load error
    }
  };

  useEffect(() => {
    void loadSessions();
  }, [backendConnected]);

  const openSession = async (sid: string) => {
    setActiveSession(sid);
    if (!backendConnected) return;
    try {
      const history = await api.getChatMessages(sid);
      setMessages(
        history.map((m) => {
          const meta = (m.metadata_json || {}) as Record<string, unknown>;
          return {
            id: String(m.id),
            sender: m.sender_type === 'user' ? 'user' : 'assistant',
            content: m.content,
            agent: m.selected_agent || undefined,
            tools: Array.isArray(meta.tools_used) ? (meta.tools_used as string[]) : undefined,
            approvalId: typeof meta.approval_id === 'string' ? meta.approval_id : undefined,
            dataSource: typeof meta.data_source === 'string' ? meta.data_source : undefined,
            externalApiCalled: meta.external_api_called === true,
            linkTo: typeof meta.link_to === 'string' ? meta.link_to : undefined,
            time: new Date(m.created_at).toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' }),
          };
        }),
      );
    } catch {
      setMessages([WELCOME_MSG]);
    }
  };

  const handleNewChat = () => {
    setActiveSession(null);
    setMessages([WELCOME_MSG]);
  };

  const submitPrompt = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || sending) return;
    const now = new Date().toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' });
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, sender: 'user', content: text, time: now }]);
    setInput('');

    if (backendConnected) {
      setSending(true);
      try {
        let sid = activeSession;
        if (!sid) {
          const created = await api.createChatSession(text.slice(0, 60), 'th');
          sid = created.session_uuid;
          setActiveSession(sid);
          void loadSessions();
        }
        const turn = await api.sendChatMessage(sid, text, allowExternalGeneral);
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            sender: 'assistant',
            agent: turn.selected_agent,
            content: turn.reply_text,
            tools: turn.tools_used,
            approvalId: turn.approval_id || undefined,
            dataSource: turn.data_source,
            externalApiCalled: turn.external_api_called,
            linkTo: turn.link_to || undefined,
            time: new Date().toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' }),
          },
        ]);
      } catch (err) {
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            sender: 'assistant',
            agent: 'ai_orchestrator',
            dataSource: 'internal_guardrail',
            content: err instanceof Error ? err.message : 'เกิดข้อผิดพลาดในการเรียก AI Orchestrator',
            time: now,
          },
        ]);
      } finally {
        setSending(false);
      }
      return;
    }

    setMessages((prev) => [
      ...prev,
      {
        id: `prev-${Date.now()}`,
        sender: 'assistant',
        agent: 'ai_orchestrator',
        dataSource: 'not_found_internal',
        content: '[โหมดพรีวิว UI] กรุณาออกจากระบบแล้วล็อกอินด้วยบัญชีจริง (owner@stdproduction.co.th) เพื่อสอบถามข้อมูลจาก PostgreSQL และคลังคู่มือภายในจริงครับ',
        time: now,
      },
    ]);
  };

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    void submitPrompt(input);
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col">
      <PageHeader
        title="AI Chatbot & Internal Copilot"
        subtitle="ตอบจากฐานข้อมูลจริงและคลังคู่มือภายในระบบเท่านั้น — เรียก API ภายนอกเฉพาะคำถามทั่วไปเมื่ออนุญาต"
        badge={
          <StatusBadge
            value={backendConnected ? 'active' : 'executing'}
            label={backendConnected ? 'Internal DB + KB Grounded' : 'UI Preview Mode'}
          />
        }
        actions={
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-navy dark:border-slate-700 dark:bg-navy-surface dark:text-slate-200">
            <input
              type="checkbox"
              checked={allowExternalGeneral}
              onChange={(e) => setAllowExternalGeneral(e.target.checked)}
              className="h-3.5 w-3.5 accent-emeraldBrand"
            />
            {allowExternalGeneral ? (
              <span className="flex items-center gap-1 text-amber-700 dark:text-warningBrand">
                <Globe className="h-3.5 w-3.5" /> อนุญาต API ภายนอก (คำถามทั่วไป)
              </span>
            ) : (
              <span className="flex items-center gap-1 text-emeraldBrand">
                <Lock className="h-3.5 w-3.5" /> เฉพาะข้อมูลในระบบเท่านั้น
              </span>
            )}
          </label>
        }
      />

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 lg:grid-cols-4">
        {/* Real Conversation History Sidebar */}
        <aside className="ent-card hidden min-h-0 flex-col p-3 lg:flex">
          <div className="mb-2 flex items-center justify-between px-1">
            <p className="flex items-center gap-1.5 text-xs font-semibold text-slate-500">
              <MessageSquare className="h-3.5 w-3.5" />
              ประวัติการสนทนา
            </p>
            <button type="button" onClick={handleNewChat} className="ent-btn-secondary px-2 py-1 text-[11px]">
              <Plus className="h-3 w-3" /> แชทใหม่
            </button>
          </div>

          <div className="flex-1 space-y-1 overflow-y-auto text-xs">
            {sessions.length === 0 ? (
              <p className="px-2 py-4 text-center text-[11px] text-slate-400">
                {backendConnected ? 'ยังไม่มีประวัติการสนทนา เริ่มพิมพ์คำถามเพื่อสร้างแชทแรก' : 'ล็อกอินจริงเพื่อโหลดประวัติจาก PostgreSQL'}
              </p>
            ) : (
              sessions.map((s) => (
                <button
                  key={s.session_uuid}
                  type="button"
                  onClick={() => void openSession(s.session_uuid)}
                  className={`w-full rounded-lg p-2.5 text-left transition ${
                    activeSession === s.session_uuid
                      ? 'bg-cyanBrand/15 font-semibold text-navy dark:text-cyanBrand'
                      : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                  }`}
                >
                  <p className="truncate">{s.title}</p>
                  <p className="mt-0.5 text-[10px] text-slate-400">
                    {new Date(s.updated_at).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })}
                  </p>
                </button>
              ))
            )}
          </div>

          <div className="mt-2 rounded-lg border border-emeraldBrand/30 bg-emeraldBrand/10 p-3 text-[11px] text-emeraldBrand">
            <p className="flex items-center gap-1.5 font-semibold">
              <ShieldCheck className="h-3.5 w-3.5" />
              Zero External Leakage
            </p>
            <p className="mt-1 opacity-90">
              ข้อมูลใน PostgreSQL และคลังคู่มือภายในจะไม่ถูกส่งออกไปยัง OpenAI API ในทุกกรณี
            </p>
          </div>
        </aside>

        {/* Main Chat Area */}
        <section className="ent-card flex min-h-0 flex-col lg:col-span-3">
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
            <div className="flex items-center gap-2 text-sm font-semibold text-navy dark:text-white">
              <Bot className="h-5 w-5 text-cyanBrand" />
              STD AI Orchestrator Channel
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={handleNewChat} className="ent-btn-secondary px-2 py-1 text-xs lg:hidden">
                <Plus className="h-3.5 w-3.5" /> ใหม่
              </button>
              <StatusBadge value="active" label="TH / EN" />
            </div>
          </div>

          {/* Quick Prompt Chips */}
          <div className="flex flex-wrap gap-1.5 border-b border-slate-100 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-navy-dark/40">
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q.label}
                type="button"
                disabled={sending}
                onClick={() => void submitPrompt(q.prompt)}
                className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-navy transition hover:border-cyanBrand hover:text-cyanBrand-dark disabled:opacity-50 dark:border-slate-700 dark:bg-navy-surface dark:text-slate-200 dark:hover:border-cyanBrand dark:hover:text-cyanBrand"
              >
                {q.label}
              </button>
            ))}
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.map((m) => (
              <div key={m.id} className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                    m.sender === 'user'
                      ? 'bg-navy text-white dark:bg-emeraldBrand'
                      : 'border border-slate-200 bg-slate-50 text-navy dark:border-slate-700 dark:bg-navy-dark dark:text-slate-100'
                  }`}
                >
                  {m.sender === 'assistant' && (
                    <div className="mb-1.5 flex flex-wrap items-center gap-2">
                      {m.agent && (
                        <span className="flex items-center gap-1 text-[11px] font-semibold text-cyanBrand-dark dark:text-cyanBrand">
                          <Cpu className="h-3.5 w-3.5" />
                          {m.agent}
                        </span>
                      )}
                      <SourceBadge dataSource={m.dataSource} externalCalled={m.externalApiCalled} />
                    </div>
                  )}
                  <p className="whitespace-pre-line leading-relaxed">{m.content}</p>
                  {m.tools && m.tools.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                      <Wrench className="h-3 w-3 text-slate-400" />
                      {m.tools.map((tool) => (
                        <span
                          key={tool}
                          className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-600 ring-1 ring-slate-200 dark:bg-navy-surface dark:text-slate-300 dark:ring-slate-700"
                        >
                          {tool}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    {m.approvalId && (
                      <button
                        type="button"
                        onClick={() => navigate('/approvals')}
                        className="flex items-center gap-1.5 rounded-lg border border-warningBrand/50 bg-warningBrand/15 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-warningBrand/25 dark:text-warningBrand"
                      >
                        <CheckSquare className="h-3.5 w-3.5" />
                        เปิดคำขออนุมัติ {m.approvalId}
                      </button>
                    )}
                    {m.linkTo && !m.approvalId && (
                      <button
                        type="button"
                        onClick={() => navigate(m.linkTo!)}
                        className="flex items-center gap-1 rounded-lg border border-cyanBrand/40 bg-cyanBrand/10 px-2.5 py-1 text-[11px] font-medium text-cyanBrand-dark hover:bg-cyanBrand/20 dark:text-cyanBrand"
                      >
                        เปิดหน้าที่เกี่ยวข้อง
                        <ArrowRight className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                  <p className="mt-1.5 text-right text-[10px] opacity-60">{m.time}</p>
                </div>
              </div>
            ))}
            <div ref={endRef} />
          </div>

          <form onSubmit={handleSend} className="border-t border-slate-200 p-3 dark:border-slate-800">
            <div className="flex gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="ถามข้อมูลในระบบหรือคู่มือภายใน (เช่น 'สรุปภาพรวมระบบ', 'คู่มือ VPN', 'คำขอรออนุมัติ')..."
                className="ent-input flex-1"
              />
              <button type="submit" disabled={sending} className="ent-btn-primary px-4">
                <Send className="h-4 w-4" />
                {sending ? 'กำลังค้น...' : 'ส่ง'}
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
};
