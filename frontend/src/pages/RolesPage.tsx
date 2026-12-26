import React, { useEffect, useState } from 'react';
import { RefreshCw, ShieldCheck, Users } from 'lucide-react';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import type { RoleSummaryItem } from '../types';

export const RolesPage: React.FC = () => {
  const [roles, setRoles] = useState<RoleSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadRoles = async () => {
    setLoading(true);
    setError('');
    try {
      setRoles(await api.listRoles());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ไม่สามารถโหลดข้อมูล Roles ได้');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadRoles();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Role & Permission Management"
        subtitle="โครงสร้าง RBAC 6 ระดับจากฐานข้อมูลจริง — ตรวจสอบสิทธิ์ที่ Backend ทุก Endpoint และทุก AI Tool"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <button type="button" onClick={() => void loadRoles()} className="ent-btn-secondary">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            รีเฟรช
          </button>
        }
      />

      {error && (
        <div className="rounded-lg border border-dangerBrand/40 bg-dangerBrand/10 px-4 py-2.5 text-xs font-medium text-dangerBrand">
          {error}
        </div>
      )}

      {loading && roles.length === 0 ? (
        <div className="ent-card p-8 text-center text-sm text-slate-500">กำลังโหลดข้อมูลจาก PostgreSQL...</div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {roles.map((r) => (
            <div key={r.code} className="ent-card flex flex-col p-5">
              <div className="flex items-center justify-between gap-2">
                <ShieldCheck className="h-5 w-5 text-emeraldBrand" />
                <div className="flex items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded-full bg-navy/10 px-2 py-0.5 text-[11px] font-medium text-navy dark:bg-slate-800 dark:text-slate-200">
                    <Users className="h-3 w-3" /> {r.user_count}
                  </span>
                  <StatusBadge value="active" label={`${r.permissions.length} perms`} />
                </div>
              </div>
              <h3 className="mt-3 text-base font-bold text-navy dark:text-white">{r.name}</h3>
              <p className="font-mono text-xs text-cyanBrand-dark dark:text-cyanBrand">{r.code}</p>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{r.description || '-'}</p>
              <div className="mt-3 flex flex-wrap gap-1 border-t border-slate-100 pt-3 dark:border-slate-800">
                {r.permissions.map((p) => (
                  <span
                    key={p}
                    className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600 dark:bg-navy-dark dark:text-slate-300"
                  >
                    {p}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
