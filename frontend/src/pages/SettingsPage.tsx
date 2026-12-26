import React, { useEffect, useState } from 'react';
import { Lock, Plus, RefreshCw, ShieldCheck } from 'lucide-react';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { SettingItem } from '../types';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const canManage = user?.role_code === 'project_owner' || user?.permissions.includes('settings:manage');

  const [settings, setSettings] = useState<SettingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({ setting_key: '', value: '', is_secret: false, description: '' });

  const loadSettings = async () => {
    setLoading(true);
    try {
      setSettings(await api.listSettings());
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'ไม่สามารถโหลดการตั้งค่าได้' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (canManage) void loadSettings();
    else setLoading(false);
  }, [canManage]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const savedKey = form.setting_key.trim();
      await api.upsertSetting(savedKey, {
        value: form.value,
        is_secret: form.is_secret,
        description: form.description || undefined,
      });
      setModalOpen(false);
      setForm({ setting_key: '', value: '', is_secret: false, description: '' });
      setNotice({ type: 'ok', text: `บันทึกการตั้งค่า ${savedKey} เรียบร้อยแล้ว (secret จะถูกเข้ารหัสและ mask)` });
      await loadSettings();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'บันทึกการตั้งค่าไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Settings"
        subtitle="การตั้งค่าระบบจริงใน PostgreSQL (ค่า Secret เข้ารหัสด้วย Fernet และไม่แสดงค่าดิบบนหน้าจอ)"
        badge={<StatusBadge value="active" label="Live & Secrets Masked" />}
        actions={
          canManage ? (
            <>
              <button type="button" onClick={() => void loadSettings()} className="ent-btn-secondary">
                <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
                รีเฟรช
              </button>
              <button type="button" onClick={() => setModalOpen(true)} className="ent-btn-emerald">
                <Plus className="h-4 w-4" />
                เพิ่ม / แก้ไข Setting
              </button>
            </>
          ) : undefined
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

      {!canManage ? (
        <div className="ent-card p-6 text-sm text-slate-500">
          เฉพาะ <span className="font-mono font-semibold text-navy dark:text-white">project_owner</span> เท่านั้นที่เข้าถึงและแก้ไข System Settings ได้
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="ent-card space-y-3 p-5 text-sm">
            <h3 className="flex items-center gap-2 font-bold text-navy dark:text-white">
              <ShieldCheck className="h-4 w-4 text-emeraldBrand" />
              Database System Settings ({settings.length})
            </h3>
            {settings.length === 0 ? (
              <p className="text-xs text-slate-500">ยังไม่มีค่า custom ในตาราง system_settings (ใช้ค่าเริ่มต้นจาก Backend Environment)</p>
            ) : (
              <div className="space-y-2 text-xs">
                {settings.map((s) => (
                  <div key={s.setting_key} className="flex items-center justify-between gap-2 rounded bg-slate-50 px-3 py-2 dark:bg-navy-dark">
                    <div className="min-w-0">
                      <p className="font-mono font-semibold text-navy dark:text-white">{s.setting_key}</p>
                      {s.description && <p className="text-[10px] text-slate-500">{s.description}</p>}
                    </div>
                    <span className="font-mono text-emeraldBrand">{s.is_secret ? s.value || '****' : s.value || '-'}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="ent-card space-y-3 p-5 text-sm">
            <h3 className="flex items-center gap-2 font-bold text-navy dark:text-white">
              <Lock className="h-4 w-4 text-cyanBrand" />
              Security Guardrail Policies
            </h3>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between rounded bg-slate-50 px-3 py-2 dark:bg-navy-dark">
                <span className="text-slate-500">Password Hashing</span>
                <span className="font-mono font-semibold text-emeraldBrand">Argon2id</span>
              </div>
              <div className="flex justify-between rounded bg-slate-50 px-3 py-2 dark:bg-navy-dark">
                <span className="text-slate-500">PII Redaction (PDPA)</span>
                <StatusBadge value="active" label="Enabled" />
              </div>
              <div className="flex justify-between rounded bg-slate-50 px-3 py-2 dark:bg-navy-dark">
                <span className="text-slate-500">Approval Payload Binding</span>
                <span className="font-mono">SHA-256 + Single-Use Nonce</span>
              </div>
              <div className="flex justify-between rounded bg-slate-50 px-3 py-2 dark:bg-navy-dark">
                <span className="text-slate-500">Audit Log Integrity</span>
                <span className="font-mono">Append-Only Hash Chain</span>
              </div>
            </div>
          </div>
        </div>
      )}

      <Modal open={modalOpen} title="เพิ่ม / แก้ไข System Setting" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleSave} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">Setting Key *</label>
            <input required className="ent-input font-mono" placeholder="เช่น approval_ttl_hours" value={form.setting_key} onChange={(e) => setForm({ ...form, setting_key: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block font-semibold">Value *</label>
            <input required type={form.is_secret ? 'password' : 'text'} className="ent-input font-mono" value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block font-semibold">Description</label>
            <input className="ent-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={form.is_secret} onChange={(e) => setForm({ ...form, is_secret: e.target.checked })} className="h-3.5 w-3.5 accent-emeraldBrand" />
            <span>เป็นข้อมูลลับ (เข้ารหัสด้วย Fernet และ mask บนหน้าจอ)</span>
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังบันทึก...' : 'บันทึก'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
