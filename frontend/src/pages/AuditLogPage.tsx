import React, { useEffect, useState } from 'react';
import { RefreshCw, ShieldCheck } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import type { AuditLogItem } from '../types';

export const AuditLogPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [chainMsg, setChainMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const loadLogs = async () => {
    setLoading(true);
    try {
      setLogs(await api.listAuditLogs());
    } catch (err) {
      setChainMsg({ type: 'err', text: err instanceof Error ? err.message : 'โหลด Audit Log ไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadLogs();
  }, []);

  const handleVerifyChain = async () => {
    try {
      const res = await api.verifyAuditChain();
      setChainMsg({
        type: res.valid ? 'ok' : 'err',
        text: res.valid
          ? `✅ Hash Chain ถูกต้องสมบูรณ์ (ตรวจสอบ ${res.checked} รายการ ไม่พบการแก้ไขย้อนหลัง)`
          : `⚠️ ตรวจพบความผิดปกติที่ ID ${res.broken_at_id}: ${res.reason}`,
      });
    } catch (err) {
      setChainMsg({ type: 'err', text: err instanceof Error ? err.message : 'ตรวจสอบ Hash Chain ล้มเหลว' });
    }
  };

  const columns: Column<AuditLogItem>[] = [
    { key: 'id', header: 'ID', render: (r) => <span className="font-mono text-xs">{r.id}</span> },
    { key: 'created_at', header: 'Timestamp', render: (r) => <span className="font-mono text-xs">{new Date(r.created_at).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'medium' })}</span> },
    { key: 'actor_role', header: 'Role / Agent', render: (r) => <span className="font-mono text-xs">{r.actor_agent || r.actor_role || '-'}</span> },
    { key: 'action', header: 'Action', render: (r) => <span className="font-mono text-xs font-semibold">{r.action}</span> },
    { key: 'resource_type', header: 'Resource', render: (r) => <span className="text-xs">{r.resource_type} ({r.resource_id || '-'})</span> },
    { key: 'outcome', header: 'Outcome', render: (r) => <StatusBadge value={r.outcome} /> },
    {
      key: 'record_hash',
      header: 'SHA-256 Hash',
      render: (r) => <span className="font-mono text-[10px] text-slate-500">{r.record_hash.slice(0, 14)}…</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit Log"
        subtitle="บันทึกกิจกรรมสำคัญจริงใน PostgreSQL แบบ Append-Only พร้อม SHA-256 Hash Chain"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadLogs()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            <button type="button" onClick={() => void handleVerifyChain()} className="ent-btn-emerald">
              <ShieldCheck className="h-4 w-4" />
              ตรวจสอบ Hash Chain
            </button>
          </>
        }
      />
      {chainMsg && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            chainMsg.type === 'ok'
              ? 'border-emeraldBrand/40 bg-emeraldBrand/10 text-emeraldBrand'
              : 'border-dangerBrand/40 bg-dangerBrand/10 text-dangerBrand'
          }`}
        >
          {chainMsg.text}
        </div>
      )}
      <DataTable
        columns={columns}
        data={logs}
        searchPlaceholder="ค้นหา Action, Role, Resource..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มีรายการ Audit Log'}
      />
    </div>
  );
};
