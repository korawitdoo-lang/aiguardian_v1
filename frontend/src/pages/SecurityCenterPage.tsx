import React, { useEffect, useState } from 'react';
import { Plus, RefreshCw, Shield, ShieldAlert, ShieldCheck } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { KpiCard } from '../components/KpiCard';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { RiskLevel, ScanScopeItem, SecurityEventItem } from '../types';

export const SecurityCenterPage: React.FC = () => {
  const { user } = useAuth();
  const isOwner = user?.role_code === 'project_owner';
  const canWrite =
    isOwner ||
    user?.role_code === 'security_admin' ||
    user?.permissions.includes('security:write');

  const [events, setEvents] = useState<SecurityEventItem[]>([]);
  const [scopes, setScopes] = useState<ScanScopeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [eventOpen, setEventOpen] = useState(false);
  const [scopeOpen, setScopeOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const [evForm, setEvForm] = useState({
    event_type: '',
    source: 'Internal Monitor',
    target: '',
    risk_level: 'Medium' as RiskLevel,
    recommended_action: '',
  });
  const [scopeForm, setScopeForm] = useState({
    scope_name: '',
    scanner_type: 'nmap' as 'nmap' | 'owasp_zap',
    target_cidr_or_domain: '',
    exclusions: '',
    valid_days: 30,
  });

  const loadData = async () => {
    setLoading(true);
    try {
      const [evts, scps] = await Promise.all([api.listSecurityEvents(), api.listScanScopes()]);
      setEvents(evts);
      setScopes(scps);
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'โหลดข้อมูลความปลอดภัยไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleCreateEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const created = await api.createSecurityEvent(evForm);
      setEventOpen(false);
      setEvForm({ event_type: '', source: 'Internal Monitor', target: '', risk_level: 'Medium', recommended_action: '' });
      setNotice({ type: 'ok', text: `บันทึก Security Event ${created.event_id} แล้ว` });
      await loadData();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'บันทึกเหตุการณ์ไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const handleCreateScope = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const created = await api.createScanScope({
        scope_name: scopeForm.scope_name,
        scanner_type: scopeForm.scanner_type,
        target_cidr_or_domain: scopeForm.target_cidr_or_domain,
        exclusions: scopeForm.exclusions || undefined,
        valid_days: Number(scopeForm.valid_days) || 30,
      });
      setScopeOpen(false);
      setScopeForm({ scope_name: '', scanner_type: 'nmap', target_cidr_or_domain: '', exclusions: '', valid_days: 30 });
      setNotice({ type: 'ok', text: `สร้าง Authorized Scan Scope "${created.scope_name}" เรียบร้อยแล้ว` });
      await loadData();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'สร้าง Scan Scope ไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const columns: Column<SecurityEventItem>[] = [
    { key: 'event_id', header: 'Event ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.event_id}</span> },
    { key: 'event_type', header: 'Event Type' },
    { key: 'source', header: 'Source' },
    { key: 'target', header: 'Target', render: (r) => <span className="font-mono text-xs">{r.target}</span> },
    { key: 'risk_level', header: 'Risk Level', render: (r) => <StatusBadge value={r.risk_level} /> },
    { key: 'detection_date', header: 'Detection Date', render: (r) => <span className="font-mono text-xs">{new Date(r.detection_date).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })}</span> },
    { key: 'recommended_action', header: 'Recommended Action', className: 'max-w-xs' },
    { key: 'security_status', header: 'Status', render: (r) => <StatusBadge value={r.security_status} /> },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Security Center"
        subtitle="ศูนย์เฝ้าระวังและวิเคราะห์เหตุการณ์ความปลอดภัยจริงจาก PostgreSQL (Security Agent)"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadData()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            {isOwner && (
              <button type="button" onClick={() => setScopeOpen(true)} className="ent-btn-secondary">
                <ShieldCheck className="h-4 w-4 text-emeraldBrand" />
                เพิ่ม Scan Scope
              </button>
            )}
            {canWrite && (
              <button type="button" onClick={() => setEventOpen(true)} className="ent-btn-emerald">
                <Plus className="h-4 w-4" />
                บันทึก Security Event
              </button>
            )}
          </>
        }
      />

      {notice && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            notice.type === 'ok'
              ? 'border-emeraldBrand/40 bg-emeraldBrand/10 text-emeraldBrand'
              : 'border-dangerBrand/40 bg-dangerBrand/10 text-dangerBrand'
          }`}
        >
          {notice.text}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Security Events" value={events.length} icon={ShieldAlert} tone="danger" />
        <KpiCard label="Authorized Scan Scopes" value={scopes.filter((s) => s.is_active).length} icon={ShieldCheck} tone="emerald" hint="Allowlist verified" />
        <KpiCard label="Live Scan Guardrail" value="LOCKED" icon={Shield} tone="cyan" hint="Requires Scope + HITL" />
      </div>

      {scopes.length > 0 && (
        <div className="ent-card p-4">
          <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">Authorized Scan Scopes</h3>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
            {scopes.map((s) => (
              <div key={s.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-700">
                <div>
                  <p className="font-semibold text-navy dark:text-white">{s.scope_name} <span className="font-mono text-cyanBrand-dark dark:text-cyanBrand">({s.scanner_type})</span></p>
                  <p className="font-mono text-[11px] text-slate-500">{s.target_cidr_or_domain}</p>
                </div>
                <StatusBadge value={s.is_active ? 'active' : 'expired'} label={s.is_active ? 'Active' : 'Inactive'} />
              </div>
            ))}
          </div>
        </div>
      )}

      <DataTable
        columns={columns}
        data={events}
        searchPlaceholder="ค้นหา Event ID, ประเภท, Target..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มี Security Events ในระบบ'}
      />

      <Modal open={eventOpen} title="บันทึก Security Event ใหม่" onClose={() => setEventOpen(false)}>
        <form onSubmit={handleCreateEvent} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">ประเภทเหตุการณ์ *</label>
            <input required className="ent-input" placeholder="เช่น Unexpected Open Port" value={evForm.event_type} onChange={(e) => setEvForm({ ...evForm, event_type: e.target.value })} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Source *</label>
              <input required className="ent-input" value={evForm.source} onChange={(e) => setEvForm({ ...evForm, source: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">Risk Level *</label>
              <select className="ent-input" value={evForm.risk_level} onChange={(e) => setEvForm({ ...evForm, risk_level: e.target.value as RiskLevel })}>
                <option value="Critical">Critical</option>
                <option value="High">High</option>
                <option value="Medium">Medium</option>
                <option value="Low">Low</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mb-1 block font-semibold">Target *</label>
            <input required className="ent-input font-mono" placeholder="10.10.20.10:8080" value={evForm.target} onChange={(e) => setEvForm({ ...evForm, target: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block font-semibold">แนวทางแก้ไขที่แนะนำ</label>
            <textarea rows={3} className="ent-input" value={evForm.recommended_action} onChange={(e) => setEvForm({ ...evForm, recommended_action: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEventOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังบันทึก...' : 'บันทึกเหตุการณ์'}</button>
          </div>
        </form>
      </Modal>

      <Modal open={scopeOpen} title="เพิ่ม Authorized Scan Scope" subtitle="เฉพาะ Project Owner เท่านั้นที่อนุมัติขอบเขตสแกนได้" onClose={() => setScopeOpen(false)}>
        <form onSubmit={handleCreateScope} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">ชื่อ Scope *</label>
            <input required className="ent-input" placeholder="Staging DMZ" value={scopeForm.scope_name} onChange={(e) => setScopeForm({ ...scopeForm, scope_name: e.target.value })} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Scanner Type</label>
              <select className="ent-input" value={scopeForm.scanner_type} onChange={(e) => setScopeForm({ ...scopeForm, scanner_type: e.target.value as 'nmap' | 'owasp_zap' })}>
                <option value="nmap">nmap</option>
                <option value="owasp_zap">owasp_zap</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block font-semibold">Valid Days</label>
              <input type="number" min={1} max={365} className="ent-input" value={scopeForm.valid_days} onChange={(e) => setScopeForm({ ...scopeForm, valid_days: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="mb-1 block font-semibold">Target CIDR / Domain (คั่นด้วย ,) *</label>
            <input required className="ent-input font-mono" placeholder="10.10.20.0/28" value={scopeForm.target_cidr_or_domain} onChange={(e) => setScopeForm({ ...scopeForm, target_cidr_or_domain: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block font-semibold">Exclusions (ถ้ามี)</label>
            <input className="ent-input font-mono" placeholder="10.10.20.1" value={scopeForm.exclusions} onChange={(e) => setScopeForm({ ...scopeForm, exclusions: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setScopeOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังบันทึก...' : 'เปิดใช้ Scope'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
