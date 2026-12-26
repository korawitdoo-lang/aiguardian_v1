import React, { useEffect, useState } from 'react';
import { Lock, RefreshCw, Upload } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { ScanScopeItem, SecurityEventItem } from '../types';

export const VulnerabilitiesPage: React.FC = () => {
  const { user, refreshPendingCount } = useAuth();
  const canWrite =
    user?.role_code === 'project_owner' ||
    user?.role_code === 'security_admin' ||
    user?.permissions.includes('security:write');

  const [events, setEvents] = useState<SecurityEventItem[]>([]);
  const [scopes, setScopes] = useState<ScanScopeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [importOpen, setImportOpen] = useState(false);
  const [scanOpen, setScanOpen] = useState(false);
  const [xmlContent, setXmlContent] = useState('');
  const [scanScopeId, setScanScopeId] = useState<number>(0);
  const [scanTarget, setScanTarget] = useState('');
  const [scannerType, setScannerType] = useState<'nmap' | 'owasp_zap'>('nmap');
  const [saving, setSaving] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [evts, scps] = await Promise.all([api.listSecurityEvents(), api.listScanScopes()]);
      setEvents(evts);
      setScopes(scps);
      if (scps.length > 0 && scanScopeId === 0) {
        setScanScopeId(scps[0].id);
      }
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'โหลดผลสแกนช่องโหว่ไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const res = await api.importNmapXml(xmlContent);
      setImportOpen(false);
      setXmlContent('');
      setNotice({ type: 'ok', text: `นำเข้าผลสแกน Nmap XML สำเร็จ ${res.imported_count} รายการ` });
      await loadData();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'นำเข้า XML ไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const handleRequestScan = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const res = await api.requestScan({ scan_scope_id: scanScopeId, target: scanTarget, scanner_type: scannerType });
      setScanOpen(false);
      setScanTarget('');
      setNotice({ type: 'ok', text: `สร้างคำขออนุมัติสแกนแล้ว: ${res.approval_id} (สถานะ: ${res.status})` });
      await refreshPendingCount();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'ส่งคำขอสแกนไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const columns: Column<SecurityEventItem>[] = [
    { key: 'event_id', header: 'Finding ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.event_id}</span> },
    { key: 'event_type', header: 'Finding / Title' },
    { key: 'target', header: 'Target', render: (r) => <span className="font-mono text-xs">{r.target}</span> },
    { key: 'source', header: 'Source / Tool' },
    { key: 'risk_level', header: 'Severity', render: (r) => <StatusBadge value={r.risk_level} /> },
    { key: 'security_status', header: 'Status', render: (r) => <StatusBadge value={r.security_status} /> },
    { key: 'recommended_action', header: 'Remediation Advice', className: 'max-w-xs' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vulnerability Scan Results"
        subtitle="ผลการตรวจสอบช่องโหว่จริงจาก PostgreSQL และนำเข้า Nmap XML (ป้องกัน XXE)"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadData()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            {canWrite && (
              <>
                <button type="button" onClick={() => setImportOpen(true)} className="ent-btn-secondary">
                  <Upload className="h-4 w-4" />
                  นำเข้า Nmap XML
                </button>
                <button type="button" onClick={() => setScanOpen(true)} disabled={scopes.length === 0} className="ent-btn-emerald" title={scopes.length === 0 ? 'ต้องสร้าง Authorized Scan Scope ในหน้า Security Center ก่อน' : ''}>
                  <Lock className="h-4 w-4" />
                  ขออนุมัติสแกน
                </button>
              </>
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

      <DataTable
        columns={columns}
        data={events}
        searchPlaceholder="ค้นหา Finding ID, Target, Severity..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มีผลสแกนช่องโหว่ในระบบ'}
      />

      <Modal open={importOpen} title="นำเข้าผลสแกน Nmap XML" subtitle="ระบบบล็อก DOCTYPE/ENTITY อัตโนมัติ (XXE Protection)" onClose={() => setImportOpen(false)}>
        <form onSubmit={handleImport} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">เลือกไฟล์ .xml หรือวางเนื้อหา XML</label>
            <input
              type="file"
              accept=".xml"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (file) setXmlContent(await file.text());
              }}
              className="ent-input"
            />
          </div>
          <textarea required rows={8} className="ent-input font-mono text-[11px]" placeholder="<nmaprun>...</nmaprun>" value={xmlContent} onChange={(e) => setXmlContent(e.target.value)} />
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setImportOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังนำเข้า...' : 'นำเข้าข้อมูล'}</button>
          </div>
        </form>
      </Modal>

      <Modal open={scanOpen} title="เสนอขออนุมัติสแกนความปลอดภัย (HITL)" subtitle="ระบบจะสร้างคำขอ Pending และไม่เริ่มสแกนจนกว่า Project Owner จะอนุมัติ" onClose={() => setScanOpen(false)}>
        <form onSubmit={handleRequestScan} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">Authorized Scan Scope *</label>
            <select className="ent-input" value={scanScopeId} onChange={(e) => setScanScopeId(Number(e.target.value))}>
              {scopes.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.scope_name} ({s.target_cidr_or_domain})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-semibold">Scanner</label>
              <select className="ent-input" value={scannerType} onChange={(e) => setScannerType(e.target.value as 'nmap' | 'owasp_zap')}>
                <option value="nmap">nmap</option>
                <option value="owasp_zap">owasp_zap</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block font-semibold">Target IP / Domain *</label>
              <input required className="ent-input font-mono" placeholder="10.10.20.10" value={scanTarget} onChange={(e) => setScanTarget(e.target.value)} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setScanOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังส่งคำขอ...' : 'ส่งขออนุมัติ'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
