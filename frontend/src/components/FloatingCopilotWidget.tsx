import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bot, Lock, Maximize2, Send, Sparkles, X } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';

export const FloatingCopilotWidget: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { backendConnected } = useAuth();
  const [open, setOpen] = useState(false);
  const [sessionUuid, setSessionUuid] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [replies, setReplies] = useState<{ who: 'user' | 'bot'; text: string }[]>([
    { who: 'bot', text: 'ถามข้อมูลในระบบหรือคู่มือภายในได้เลยครับ (โหมดข้อมูลภายในเท่านั้น — ไม่เรียก API ภายนอก)' },
  ]);

  if (location.pathname === '/chat') return null;

  const sendQuick = async (text: string) => {
    const clean = text.trim();
    if (!clean || busy) return;
    setReplies((prev) => [...prev, { who: 'user', text: clean }]);
    setInput('');
    if (!backendConnected) {
      setReplies((prev) => [...prev, { who: 'bot', text: 'กรุณาล็อกอินจริงเพื่อดึงข้อมูลจาก PostgreSQL และคลังคู่มือภายในครับ' }]);
      return;
    }
    setBusy(true);
    try {
      let sid = sessionUuid;
      if (!sid) {
        const s = await api.createChatSession(`Quick: ${clean.slice(0, 40)}`, 'th');
        sid = s.session_uuid;
        setSessionUuid(sid);
      }
      const res = await api.sendChatMessage(sid, clean, false);
      setReplies((prev) => [...prev, { who: 'bot', text: res.reply_text }]);
    } catch (err) {
      setReplies((prev) => [...prev, { who: 'bot', text: err instanceof Error ? err.message : 'เกิดข้อผิดพลาด' }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed bottom-6 right-6 z-40">
      {open ? (
        <div className="guardian-enter flex h-[450px] w-[345px] flex-col overflow-hidden rounded-[22px] border border-navy/[0.1] bg-white/88 shadow-elevated backdrop-blur-2xl dark:border-white/[0.12] dark:bg-navy-surface/88 dark:shadow-elevatedDark sm:w-[385px]">
          <div
            className="flex items-center justify-between px-4 py-3 text-white"
            style={{
              background: 'linear-gradient(135deg, #10233F 0%, #0E1C33 100%)',
              boxShadow: 'inset 0 -1px 0 rgba(255,255,255,0.08)',
            }}
          >
            <div className="flex items-center gap-2.5 text-[12.5px] font-semibold tracking-[-0.01em]">
              <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-cyanBrand/20 ring-1 ring-cyanBrand/35">
                <Bot className="h-3.5 w-3.5 text-cyanBrand" />
              </span>
              <span>Guardian Copilot</span>
              <span className="flex items-center gap-1 rounded-full bg-emeraldBrand/20 px-2 py-0.5 font-mono text-[9.5px] font-medium text-emerald-200 ring-1 ring-emeraldBrand/30">
                <Lock className="h-2.5 w-2.5" /> INTERNAL
              </span>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  navigate('/chat');
                }}
                className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
                title="เปิดหน้าแชทเต็ม"
              >
                <Maximize2 className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 border-b border-navy/[0.06] bg-navy/[0.02] px-3 py-2 dark:border-white/[0.06] dark:bg-white/[0.02]">
            {['สรุปภาพรวมระบบ', 'คำขอรออนุมัติ', 'รายการ ticket', 'คู่มือ VPN'].map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => void sendQuick(q)}
                className="rounded-full border border-navy/[0.09] bg-white/90 px-2.5 py-1 text-[10.5px] font-medium text-navy transition hover:border-cyanBrand hover:text-cyanBrand-dark dark:border-white/[0.1] dark:bg-white/[0.06] dark:text-slate-200 dark:hover:border-cyanBrand dark:hover:text-cyanBrand"
              >
                {q}
              </button>
            ))}
          </div>

          <div className="flex-1 space-y-2.5 overflow-y-auto p-3.5 text-[12.5px]">
            {replies.map((r, idx) => (
              <div key={idx} className={`flex ${r.who === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-[88%] whitespace-pre-line rounded-2xl px-3.5 py-2.5 leading-relaxed ${
                    r.who === 'user'
                      ? 'rounded-br-md bg-navy text-white dark:bg-emeraldBrand'
                      : 'rounded-bl-md border border-navy/[0.06] bg-navy/[0.035] text-navy dark:border-white/[0.07] dark:bg-white/[0.05] dark:text-slate-100'
                  }`}
                >
                  {r.text}
                </div>
              </div>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendQuick(input);
            }}
            className="flex items-center gap-2 border-t border-navy/[0.06] bg-white/70 p-2.5 backdrop-blur dark:border-white/[0.06] dark:bg-navy-dark/50"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="ถามข้อมูลในระบบ..."
              className="ent-input flex-1 rounded-full py-1.5 text-[12.5px]"
            />
            <button
              type="submit"
              disabled={busy}
              className="ent-btn-primary h-8 w-8 shrink-0 rounded-full p-0"
              aria-label="Send"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="group flex items-center gap-2.5 rounded-full px-4 py-2.5 text-[12.5px] font-semibold tracking-[-0.01em] text-white shadow-orb backdrop-blur-xl transition-all duration-200 hover:-translate-y-0.5 hover:scale-[1.03]"
          style={{
            background: 'linear-gradient(135deg, #10233F 0%, #14335A 52%, #13876A 100%)',
          }}
          title="เปิด AI Copilot"
        >
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-cyanBrand/20 ring-1 ring-cyanBrand/45">
            <Sparkles className="h-3.5 w-3.5 text-cyanBrand transition-transform duration-300 group-hover:rotate-12" />
          </span>
          <span>AI Copilot</span>
        </button>
      )}
    </div>
  );
};
