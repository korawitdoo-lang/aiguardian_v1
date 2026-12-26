import React, { useEffect, useState } from 'react';
import { Edit2, Plus, RefreshCw } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { TicketItem } from '../types';

export const HelpdeskPage: React.FC = () => {
  const { user } = useAuth();
  const canUpdate =
    user?.role_code === 'project_owner' ||
    user?.role_code === 'it_admin' ||
    user?.role_code === 'it_technician' ||
    user?.permissions.includes('ticket:update');
  const canCreate = user?.permissions.includes('ticket:create') ?? true;

  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<TicketItem | null>(null);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    department: user?.department || 'IT',
    problem_category: 'Network / VPN',
    description: '',
    priority: 'medium' as 'low' | 'medium' | 'high' | 'critical',
  });
  const [editStatus, setEditStatus] = useState('in_progress');
  const [editResolution, setEditResolution] = useState('');

  const loadTickets = async () => {
    setLoading(true);
    try {
      setTickets(await api.listTickets());
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'โหลดรายการ Ticket ไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadTickets();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const created = await api.createTicket(form);
      setCreateOpen(false);
      setForm({ department: user?.department || 'IT', problem_category: 'Network / VPN', description: '', priority: 'medium' });
      setNotice({ type: 'ok', text: `สร้าง Ticket ${created.ticket_id} ลงฐานข้อมูลแล้ว` });
      await loadTickets();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'สร้าง Ticket ไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setSaving(true);
    try {
      await api.updateTicket(editTarget.ticket_id, {
        status: editStatus,
        resolution: editResolution || undefined,
      });
      setEditTarget(null);
      setNotice({ type: 'ok', text: `อัปเดตสถานะ ${editTarget.ticket_id} เป็น ${editStatus} แล้ว` });
      await loadTickets();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'อัปเดต Ticket ไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const columns: Column<TicketItem>[] = [
    { key: 'ticket_id', header: 'Ticket ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.ticket_id}</span> },
    { key: 'department', header: 'Department' },
    { key: 'problem_category', header: 'Category' },
    { key: 'description', header: 'Description', className: 'max-w-xs' },
    { key: 'priority', header: 'Priority', render: (r) => <StatusBadge value={r.priority} /> },
    { key: 'status', header: 'Status', render: (r) => <StatusBadge value={r.status} /> },
    { key: 'created_date', header: 'Created', render: (r) => <span className="font-mono text-xs">{new Date(r.created_date).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })}</span> },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) =>
        canUpdate ? (
          <button
            type="button"
            onClick={() => {
              setEditTarget(r);
              setEditStatus(r.status);
              setEditResolution(r.resolution || '');
            }}
            className="ent-btn-secondary px-2.5 py-1 text-xs"
          >
            <Edit2 className="h-3.5 w-3.5" />
            จัดการ
          </button>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="IT Helpdesk & Tickets"
        subtitle="จัดการและติดตามใบแจ้งปัญหา IT จริงจาก PostgreSQL (บังคับ Object-level ACL)"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadTickets()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            {canCreate && (
              <button type="button" onClick={() => setCreateOpen(true)} className="ent-btn-emerald">
                <Plus className="h-4 w-4" />
                สร้าง Ticket ใหม่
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
        data={tickets}
        searchPlaceholder="ค้นหา Ticket ID, หมวดหมู่, แผนก..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มีรายการ Ticket ในระบบ'}
      />

      <Modal open={createOpen} title="สร้าง IT Ticket ใหม่" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">แผนก *</label>
              <input required className="ent-input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">ความเร่งด่วน *</label>
              <select className="ent-input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value as 'low' | 'medium' | 'high' | 'critical' })}>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mb-1 block font-semibold">หมวดหมู่ปัญหา *</label>
            <input required className="ent-input" value={form.problem_category} onChange={(e) => setForm({ ...form, problem_category: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block font-semibold">รายละเอียดปัญหา *</label>
            <textarea required minLength={5} rows={4} className="ent-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังสร้าง...' : 'บันทึก Ticket'}</button>
          </div>
        </form>
      </Modal>

      <Modal open={editTarget !== null} title={`อัปเดต Ticket: ${editTarget?.ticket_id || ''}`} onClose={() => setEditTarget(null)}>
        <form onSubmit={handleUpdate} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">สถานะ</label>
            <select className="ent-input" value={editStatus} onChange={(e) => setEditStatus(e.target.value)}>
              <option value="open">open</option>
              <option value="in_progress">in_progress</option>
              <option value="pending_user">pending_user</option>
              <option value="resolved">resolved</option>
              <option value="closed">closed</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block font-semibold">แนวทางแก้ไข / Resolution</label>
            <textarea rows={3} className="ent-input" value={editResolution} onChange={(e) => setEditResolution(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditTarget(null)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-primary">{saving ? 'กำลังบันทึก...' : 'อัปเดตสถานะ'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
