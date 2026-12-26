import React, { useEffect, useState } from 'react';
import { Edit2, RefreshCw, UserPlus } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { AdminUserItem } from '../types';

const ROLE_OPTIONS = [
  'project_owner',
  'security_admin',
  'it_admin',
  'it_technician',
  'employee',
  'auditor',
] as const;

export const UsersPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const canWrite =
    currentUser?.role_code === 'project_owner' ||
    currentUser?.role_code === 'it_admin' ||
    currentUser?.permissions.includes('users:write');
  const isOwner = currentUser?.role_code === 'project_owner';

  const [users, setUsers] = useState<AdminUserItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    employee_id: '',
    employee_name: '',
    department: 'IT Operations',
    position: '',
    email: '',
    password: '',
    role_code: 'employee',
  });

  // Edit modal
  const [editTarget, setEditTarget] = useState<AdminUserItem | null>(null);
  const [editForm, setEditForm] = useState({
    employee_name: '',
    department: '',
    position: '',
    role_code: 'employee',
    account_status: 'active' as 'active' | 'inactive' | 'locked' | 'pending',
  });

  const loadUsers = async () => {
    setLoading(true);
    try {
      const data = await api.listUsers();
      setUsers(data);
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'โหลดรายชื่อผู้ใช้ไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadUsers();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setSaving(true);
    try {
      const created = await api.createUser(form);
      setCreateOpen(false);
      setForm({
        employee_id: '',
        employee_name: '',
        department: 'IT Operations',
        position: '',
        email: '',
        password: '',
        role_code: 'employee',
      });
      setNotice({ type: 'ok', text: `เพิ่มผู้ใช้งาน ${created.employee_name} (${created.email}) ลงฐานข้อมูลแล้ว` });
      await loadUsers();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'เพิ่มผู้ใช้งานไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const openEdit = (u: AdminUserItem) => {
    setEditTarget(u);
    setEditForm({
      employee_name: u.employee_name,
      department: u.department,
      position: u.position,
      role_code: u.role_code,
      account_status: (u.account_status as 'active' | 'inactive' | 'locked' | 'pending') || 'active',
    });
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setNotice(null);
    setSaving(true);
    try {
      const updated = await api.updateUser(editTarget.id, editForm);
      setEditTarget(null);
      setNotice({ type: 'ok', text: `อัปเดตผู้ใช้ ${updated.employee_name} เรียบร้อยแล้ว` });
      await loadUsers();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'อัปเดตผู้ใช้ไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const columns: Column<AdminUserItem>[] = [
    { key: 'employee_id', header: 'Employee ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.employee_id}</span> },
    { key: 'employee_name', header: 'Name' },
    { key: 'department', header: 'Department' },
    { key: 'position', header: 'Position' },
    { key: 'email', header: 'Email' },
    { key: 'role_code', header: 'Role', render: (r) => <span className="font-mono text-xs text-cyanBrand-dark dark:text-cyanBrand">{r.role_code}</span> },
    { key: 'mfa_enabled', header: 'MFA', render: (r) => <StatusBadge value={r.mfa_enabled ? 'active' : 'expired'} label={r.mfa_enabled ? 'Enabled' : 'Off'} /> },
    { key: 'account_status', header: 'Status', render: (r) => <StatusBadge value={r.account_status} /> },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) =>
        canWrite && (isOwner || r.role_code !== 'project_owner') ? (
          <button type="button" onClick={() => openEdit(r)} className="ent-btn-secondary px-2.5 py-1 text-xs">
            <Edit2 className="h-3.5 w-3.5" />
            แก้ไข
          </button>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  const assignableRoles = isOwner ? ROLE_OPTIONS : ROLE_OPTIONS.filter((r) => r !== 'project_owner');

  return (
    <div className="space-y-6">
      <PageHeader
        title="User Management"
        subtitle="บริหารจัดการบัญชีพนักงานจริงใน PostgreSQL พร้อมการคุมสิทธิ์และ Audit Log"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadUsers()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            {canWrite && (
              <button type="button" onClick={() => setCreateOpen(true)} className="ent-btn-emerald">
                <UserPlus className="h-4 w-4" />
                เพิ่มผู้ใช้งาน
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
        data={users}
        searchPlaceholder="ค้นหา Employee ID, ชื่อ, อีเมล, Role..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ไม่พบผู้ใช้งานในระบบ'}
      />

      {/* Create User Modal */}
      <Modal
        open={createOpen}
        title="เพิ่มผู้ใช้งานใหม่"
        subtitle="รหัสผ่านจะถูกเข้ารหัสด้วย Argon2id ก่อนบันทึกลงฐานข้อมูล"
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Employee ID *</label>
              <input
                required
                className="ent-input"
                placeholder="เช่น EMP-010"
                value={form.employee_id}
                onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold">Role *</label>
              <select
                className="ent-input"
                value={form.role_code}
                onChange={(e) => setForm({ ...form, role_code: e.target.value })}
              >
                {assignableRoles.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block font-semibold">ชื่อ-นามสกุล *</label>
            <input
              required
              className="ent-input"
              placeholder="สมชาย ใจดี"
              value={form.employee_name}
              onChange={(e) => setForm({ ...form, employee_name: e.target.value })}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">แผนก (Department) *</label>
              <input
                required
                className="ent-input"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold">ตำแหน่ง (Position) *</label>
              <input
                required
                className="ent-input"
                placeholder="IT Support"
                value={form.position}
                onChange={(e) => setForm({ ...form, position: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block font-semibold">อีเมลองค์กร *</label>
            <input
              required
              type="email"
              className="ent-input"
              placeholder="user@stdproduction.co.th"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>

          <div>
            <label className="mb-1 block font-semibold">รหัสผ่านเริ่มต้น (อย่างน้อย 10 ตัวอักษร) *</label>
            <input
              required
              minLength={10}
              type="password"
              className="ent-input"
              placeholder="••••••••••"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="ent-btn-secondary">
              ยกเลิก
            </button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">
              {saving ? 'กำลังบันทึก...' : 'บันทึกผู้ใช้งาน'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Edit User Modal */}
      <Modal
        open={editTarget !== null}
        title={`แก้ไขผู้ใช้งาน: ${editTarget?.employee_id || ''}`}
        subtitle={editTarget?.email}
        onClose={() => setEditTarget(null)}
      >
        <form onSubmit={handleUpdate} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">ชื่อ-นามสกุล</label>
            <input
              required
              className="ent-input"
              value={editForm.employee_name}
              onChange={(e) => setEditForm({ ...editForm, employee_name: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">แผนก</label>
              <input
                required
                className="ent-input"
                value={editForm.department}
                onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold">ตำแหน่ง</label>
              <input
                required
                className="ent-input"
                value={editForm.position}
                onChange={(e) => setEditForm({ ...editForm, position: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Role</label>
              <select
                className="ent-input"
                value={editForm.role_code}
                onChange={(e) => setEditForm({ ...editForm, role_code: e.target.value })}
              >
                {assignableRoles.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-semibold">สถานะบัญชี</label>
              <select
                className="ent-input"
                value={editForm.account_status}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    account_status: e.target.value as 'active' | 'inactive' | 'locked' | 'pending',
                  })
                }
              >
                <option value="active">active</option>
                <option value="inactive">inactive</option>
                <option value="locked">locked</option>
                <option value="pending">pending</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditTarget(null)} className="ent-btn-secondary">
              ยกเลิก
            </button>
            <button type="submit" disabled={saving} className="ent-btn-primary">
              {saving ? 'กำลังอัปเดต...' : 'บันทึกการเปลี่ยนแปลง'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
