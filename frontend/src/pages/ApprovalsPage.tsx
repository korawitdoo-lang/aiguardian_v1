import React, { useEffect, useState } from 'react';
import { CheckCircle2, Clock, RefreshCw, ShieldCheck, XCircle } from 'lucide-react';
import { DiffView } from '../components/DiffView';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { ApprovalItem } from '../types';

const STATUS_FILTERS = ['All', 'Pending', 'Approved', 'Rejected', 'Revision Required', 'Executing', 'Completed', 'Failed', 'Expired'];

export const ApprovalsPage: React.FC = () => {
  const { user, refreshPendingCount } = useAuth();
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('All');
  const [selected, setSelected] = useState<ApprovalItem | null>(null);
  const [note, setNote] = useState('');
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const loadFromBackend = async () => {
    setLoading(true);
    try {
      const data = await api.listApprovals();
      setItems(data);
      setSelected((prev) => {
        if (prev) {
          const updated = data.find((d) => d.approval_id === prev.approval_id);
          if (updated) return updated;
        }
        return data[0] || null;
      });
      await refreshPendingCount();
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'ไม่สามารถดึงข้อมูลจาก Backend ได้' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadFromBackend();
  }, []);

  const filtered = filter === 'All' ? items : items.filter((i) => i.approval_status === filter);

  const handleDecision = async (action: 'approve' | 'reject' | 'revise') => {
    if (!selected) return;
    setFeedback(null);
    try {
      if (action === 'approve') {
        await api.approve(selected.approval_id, selected.payload_sha256, note || 'Approved via UI');
        setFeedback({ type: 'ok', text: `อนุมัติคำขอ ${selected.approval_id} เรียบร้อยแล้ว` });
      } else if (action === 'reject') {
        await api.reject(selected.approval_id, note || 'Rejected by Project Owner');
        setFeedback({ type: 'ok', text: `ปฏิเสธคำขอ ${selected.approval_id} เรียบร้อยแล้ว` });
      } else {
        await api.revise(selected.approval_id, note || 'Please revise parameters');
        setFeedback({ type: 'ok', text: `ส่งคำขอ ${selected.approval_id} กลับไปแก้ไขรายละเอียดแล้ว` });
      }
      setNote('');
      await loadFromBackend();
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'การดำเนินการถูกปฏิเสธโดย Backend' });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Human Approval Center"
        subtitle="ศูนย์กลางอนุมัติจริงจาก PostgreSQL — ตรวจสอบตัวตนและสิทธิ์จาก Backend เท่านั้น"
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emeraldBrand/30 bg-emeraldBrand/10 px-2.5 py-0.5 text-xs font-medium text-emeraldBrand">
            <ShieldCheck className="h-3.5 w-3.5" />
            Live · SHA-256 Payload Bound
          </span>
        }
        actions={
          <button type="button" onClick={() => void loadFromBackend()} className="ent-btn-secondary">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            รีเฟรช
          </button>
        }
      />

      {feedback && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            feedback.type === 'ok'
              ? 'border-emeraldBrand/40 bg-emeraldBrand/10 text-emeraldBrand'
              : 'border-dangerBrand/40 bg-dangerBrand/10 text-dangerBrand'
          }`}
        >
          {feedback.text}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((st) => {
          const count =
            st === 'All'
              ? items.length
              : items.filter((i) => i.approval_status === st).length;
          return (
            <button
              key={st}
              type="button"
              onClick={() => setFilter(st)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
                filter === st
                  ? 'border-navy bg-navy text-white dark:border-cyanBrand dark:bg-cyanBrand dark:text-navy'
                  : 'border-slate-300 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-surface dark:text-slate-300'
              }`}
            >
              <span>{st}</span>
              <span
                className={`tabular-nums rounded-full px-1.5 py-[0.5px] text-[10px] font-bold ${
                  filter === st
                    ? 'bg-white/20 text-white dark:bg-navy/20 dark:text-navy'
                    : count > 0
                      ? 'bg-cyanBrand/15 text-cyanBrand-dark dark:text-cyanBrand'
                      : 'bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500'
                }`}
              >
                {count}
              </span>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-5">
        <div className="space-y-3 lg:col-span-2">
          {filtered.length === 0 ? (
            <div className="ent-card p-6 text-center text-sm text-slate-500">
              {loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ไม่มีคำขอในสถานะนี้'}
            </div>
          ) : (
            filtered.map((item) => (
              <button
                key={item.approval_id}
                type="button"
                onClick={() => setSelected(item)}
                className={`ent-card w-full p-4 text-left transition ${
                  selected?.approval_id === item.approval_id
                    ? 'border-cyanBrand ring-2 ring-cyanBrand/25'
                    : 'hover:border-slate-300 dark:hover:border-slate-600'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-navy dark:text-white">{item.approval_id}</span>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge value={item.risk_level} />
                    <StatusBadge value={item.approval_status} />
                  </div>
                </div>
                <p className="mt-2 text-sm font-medium text-navy dark:text-slate-100">{item.action_description}</p>
                <p className="mt-1.5 flex items-center gap-1 text-[11px] text-slate-500">
                  <Clock className="h-3 w-3" />
                  Agent: {item.requested_agent} · Tool: <span className="font-mono">{item.tool_name}</span>
                </p>
              </button>
            ))
          )}
        </div>

        <div className="ent-card p-5 lg:col-span-3">
          {!selected ? (
            <p className="text-sm text-slate-500">เลือกรายการคำขอทางซ้ายเพื่อตรวจสอบรายละเอียด</p>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                <div>
                  <h2 className="text-lg font-bold text-navy dark:text-white">{selected.approval_id}</h2>
                  <p className="font-mono text-xs text-slate-500">Request: {selected.request_id}</p>
                </div>
                <div className="flex gap-2">
                  <StatusBadge value={selected.risk_level} />
                  <StatusBadge value={selected.approval_status} />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
                <div className="rounded-lg bg-slate-50 p-3 dark:bg-navy-dark">
                  <p className="font-semibold text-slate-500">เหตุผลความจำเป็น</p>
                  <p className="mt-1 text-navy dark:text-slate-100">{selected.rationale}</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 dark:bg-navy-dark">
                  <p className="font-semibold text-slate-500">ผลกระทบที่คาดว่าจะเกิด</p>
                  <p className="mt-1 text-navy dark:text-slate-100">{selected.impact_summary}</p>
                </div>
              </div>

              <div>
                <p className="mb-1 text-xs font-semibold text-slate-500">Canonical Command Payload (Locked by SHA-256)</p>
                <pre className="overflow-x-auto rounded-lg bg-navy-dark p-3 font-mono text-xs text-cyanBrand">
                  {selected.canonical_payload_json}
                </pre>
                <p className="mt-1 break-all font-mono text-[10px] text-slate-500">
                  SHA-256: {selected.payload_sha256}
                </p>
              </div>

              <DiffView before={selected.before_state_json} after={selected.after_state_json} />

              {selected.approval_status === 'Pending' && user?.role_code === 'project_owner' && (
                <div className="space-y-3 border-t border-slate-200 pt-4 dark:border-slate-800">
                  <textarea
                    rows={2}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="หมายเหตุการอนุมัติ / เหตุผลการปฏิเสธ / รายละเอียดที่ขอแก้ไข..."
                    className="ent-input"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button type="button" onClick={() => void handleDecision('approve')} className="ent-btn-emerald">
                      <CheckCircle2 className="h-4 w-4" />
                      อนุมัติ (Approve)
                    </button>
                    <button type="button" onClick={() => void handleDecision('revise')} className="ent-btn-secondary">
                      ขอแก้ไข (Revision)
                    </button>
                    <button type="button" onClick={() => void handleDecision('reject')} className="ent-btn-danger">
                      <XCircle className="h-4 w-4" />
                      ปฏิเสธ (Reject)
                    </button>
                  </div>
                </div>
              )}

              {selected.history.length > 0 && (
                <div className="border-t border-slate-200 pt-3 dark:border-slate-800">
                  <p className="mb-2 text-xs font-semibold text-slate-500">Approval Audit Timeline</p>
                  <div className="space-y-1.5 text-xs">
                    {selected.history.map((h) => (
                      <div key={h.id} className="flex items-center justify-between rounded bg-slate-50 px-3 py-1.5 dark:bg-navy-dark">
                        <span>
                          <strong>{h.from_status || 'NEW'}</strong> → <strong>{h.to_status}</strong> {h.note ? `· ${h.note}` : ''}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">{new Date(h.created_at).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
