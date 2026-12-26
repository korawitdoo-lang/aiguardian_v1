import React, { useEffect, useState } from 'react';
import { Edit2, Plus, QrCode, RefreshCw } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/DataTable';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { AssetItem } from '../types';

export const AssetsPage: React.FC = () => {
  const navigate = useNavigate();
  const { user, refreshPendingCount } = useAuth();
  const canWrite =
    user?.role_code === 'project_owner' ||
    user?.role_code === 'it_admin' ||
    user?.permissions.includes('asset:write');

  const [assets, setAssets] = useState<AssetItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<AssetItem | null>(null);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    asset_name: '',
    asset_type: 'Server',
    brand: '',
    model: '',
    serial_number: '',
    ip_address: '',
    mac_address: '',
    department: 'IT Infrastructure',
    asset_status: 'active',
    qr_code: '',
  });

  const [editStatus, setEditStatus] = useState('active');
  const [editDept, setEditDept] = useState('');

  const loadAssets = async () => {
    setLoading(true);
    try {
      setAssets(await api.listAssets());
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'โหลดทรัพย์สินไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAssets();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setSaving(true);
    try {
      const created = await api.createAsset({
        asset_name: form.asset_name,
        asset_type: form.asset_type,
        brand: form.brand,
        model: form.model,
        serial_number: form.serial_number,
        ip_address: form.ip_address || undefined,
        mac_address: form.mac_address || undefined,
        department: form.department,
        asset_status: form.asset_status,
        qr_code: form.qr_code || undefined,
      });
      setCreateOpen(false);
      setForm({
        asset_name: '',
        asset_type: 'Server',
        brand: '',
        model: '',
        serial_number: '',
        ip_address: '',
        mac_address: '',
        department: 'IT Infrastructure',
        asset_status: 'active',
        qr_code: '',
      });
      setNotice({ type: 'ok', text: `เพิ่มทรัพย์สิน ${created.asset_id} (QR: ${created.qr_code}) เรียบร้อยแล้ว` });
      await Promise.all([loadAssets(), refreshPendingCount()]);
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'เพิ่มทรัพย์สินไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setSaving(true);
    try {
      await api.updateAsset(editTarget.asset_id, {
        asset_status: editStatus,
        department: editDept,
      });
      setEditTarget(null);
      setNotice({ type: 'ok', text: `อัปเดตทรัพย์สิน ${editTarget.asset_id} แล้ว` });
      await loadAssets();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'อัปเดตทรัพย์สินไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const columns: Column<AssetItem>[] = [
    { key: 'asset_id', header: 'Asset ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.asset_id}</span> },
    { key: 'asset_name', header: 'Asset Name' },
    { key: 'asset_type', header: 'Type' },
    { key: 'brand', header: 'Brand / Model', render: (r) => `${r.brand} ${r.model}`.trim() || '-' },
    { key: 'serial_number', header: 'Serial Number', render: (r) => <span className="font-mono text-xs">{r.serial_number}</span> },
    { key: 'ip_address', header: 'IP Address', render: (r) => <span className="font-mono text-xs">{r.ip_address || '-'}</span> },
    { key: 'department', header: 'Department' },
    { key: 'asset_status', header: 'Status', render: (r) => <StatusBadge value={r.asset_status} /> },
    { key: 'qr_code', header: 'QR', render: (r) => <span className="font-mono text-xs text-cyanBrand-dark dark:text-cyanBrand">{r.qr_code}</span> },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) =>
        canWrite ? (
          <button
            type="button"
            onClick={() => {
              setEditTarget(r);
              setEditStatus(r.asset_status);
              setEditDept(r.department);
            }}
            className="ent-btn-secondary px-2.5 py-1 text-xs"
          >
            <Edit2 className="h-3.5 w-3.5" />
            แก้ไข
          </button>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="IT Asset Management"
        subtitle="ทะเบียนทรัพย์สิน IT จากฐานข้อมูล PostgreSQL พร้อม Serial Number, IP/MAC และ QR Code"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadAssets()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            <button type="button" onClick={() => navigate('/qr-scanner')} className="ent-btn-secondary">
              <QrCode className="h-4 w-4" />
              สแกน QR
            </button>
            {canWrite && (
              <button type="button" onClick={() => setCreateOpen(true)} className="ent-btn-emerald">
                <Plus className="h-4 w-4" />
                เพิ่มทรัพย์สิน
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

      <DataTable
        columns={columns}
        data={assets}
        searchPlaceholder="ค้นหา Asset ID, Serial, IP, แผนก..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มีทรัพย์สิน IT ในระบบ'}
      />

      <Modal open={createOpen} title="เพิ่มทรัพย์สิน IT ใหม่" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">ชื่อทรัพย์สิน *</label>
              <input required className="ent-input" value={form.asset_name} onChange={(e) => setForm({ ...form, asset_name: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">ประเภท *</label>
              <input required className="ent-input" placeholder="Server / Laptop / Network" value={form.asset_type} onChange={(e) => setForm({ ...form, asset_type: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Brand</label>
              <input className="ent-input" value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">Model</label>
              <input className="ent-input" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Serial Number *</label>
              <input required className="ent-input font-mono" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">QR Code (เว้นว่างให้สร้างอัตโนมัติ)</label>
              <input className="ent-input font-mono" value={form.qr_code} onChange={(e) => setForm({ ...form, qr_code: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">IP Address</label>
              <input className="ent-input font-mono" placeholder="10.10.20.50" value={form.ip_address} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">MAC Address</label>
              <input className="ent-input font-mono" value={form.mac_address} onChange={(e) => setForm({ ...form, mac_address: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">แผนก *</label>
              <input required className="ent-input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">สถานะ</label>
              <select className="ent-input" value={form.asset_status} onChange={(e) => setForm({ ...form, asset_status: e.target.value })}>
                <option value="active">active</option>
                <option value="in_maintenance">in_maintenance</option>
                <option value="retired">retired</option>
                <option value="lost">lost</option>
                <option value="disposed">disposed</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังบันทึก...' : 'บันทึกทรัพย์สิน'}</button>
          </div>
        </form>
      </Modal>

      <Modal open={editTarget !== null} title={`แก้ไขทรัพย์สิน: ${editTarget?.asset_id || ''}`} onClose={() => setEditTarget(null)}>
        <form onSubmit={handleUpdate} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">แผนก</label>
            <input required className="ent-input" value={editDept} onChange={(e) => setEditDept(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block font-semibold">สถานะทรัพย์สิน</label>
            <select className="ent-input" value={editStatus} onChange={(e) => setEditStatus(e.target.value)}>
              <option value="active">active</option>
              <option value="in_maintenance">in_maintenance</option>
              <option value="retired">retired</option>
              <option value="lost">lost</option>
              <option value="disposed">disposed</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditTarget(null)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-primary">{saving ? 'กำลังบันทึก...' : 'อัปเดต'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
