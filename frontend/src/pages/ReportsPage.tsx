import React, { useEffect, useState } from 'react';
import { Download, FileSpreadsheet, RefreshCw } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const ReportsPage: React.FC = () => {
  const [itRep, setItRep] = useState({ assets_total: 0, tickets_total: 0, tickets_open: 0, tickets_resolved: 0 });
  const [secRep, setSecRep] = useState<{ total_events: number; by_risk_level: Record<string, number> }>({
    total_events: 0,
    by_risk_level: {},
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadReports = async () => {
    setLoading(true);
    setError('');
    try {
      const [it, sec] = await Promise.all([api.itReport(), api.securityReport()]);
      setItRep(it);
      setSecRep(sec);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ไม่สามารถโหลดรายงานได้');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadReports();
  }, []);

  const riskChartData = ['Critical', 'High', 'Medium', 'Low'].map((name) => ({
    name,
    count: secRep.by_risk_level[name] || 0,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Analytics"
        subtitle="รายงานจริงจาก PostgreSQL (ส่งออก CSV UTF-8 พร้อมป้องกัน Formula Injection)"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadReports()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            <a href={api.exportReportUrl('tickets')} className="ent-btn-emerald">
              <FileSpreadsheet className="h-4 w-4" />
              Export Tickets CSV
            </a>
          </>
        }
      />

      {error && (
        <div className="rounded-lg border border-dangerBrand/40 bg-dangerBrand/10 px-4 py-2.5 text-xs text-dangerBrand">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="ent-card p-5">
          <h3 className="text-sm font-bold text-navy dark:text-white">Security Events by Risk Level</h3>
          <p className="mt-1 text-xs text-slate-500">รวมทั้งหมด {secRep.total_events} เหตุการณ์ในฐานข้อมูล</p>
          <div className="mt-4 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={riskChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} stroke="#64748b" />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#64748b" />
                <Tooltip />
                <Bar dataKey="count" name="Events" fill="#21C6D7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="ent-card p-5">
          <h3 className="text-sm font-bold text-navy dark:text-white">ดาวน์โหลดรายงานข้อมูลจริง (CSV)</h3>
          <p className="mt-1 text-xs text-slate-500">
            ทรัพย์สิน IT: {itRep.assets_total} · Tickets ทั้งหมด: {itRep.tickets_total} (Open {itRep.tickets_open} / Resolved {itRep.tickets_resolved})
          </p>
          <div className="mt-4 space-y-2.5 text-xs">
            {[
              { label: `IT Assets Inventory Report (${itRep.assets_total} รายการ)`, type: 'assets' as const },
              { label: `IT Helpdesk & Tickets Report (${itRep.tickets_total} รายการ)`, type: 'tickets' as const },
              { label: `Cybersecurity Events Report (${secRep.total_events} รายการ)`, type: 'security' as const },
            ].map((item) => (
              <a
                key={item.type}
                href={api.exportReportUrl(item.type)}
                className="flex items-center justify-between rounded-lg border border-slate-200 p-3 transition hover:border-emeraldBrand hover:bg-emeraldBrand/5 dark:border-slate-700"
              >
                <span className="font-medium text-navy dark:text-slate-100">{item.label}</span>
                <Download className="h-4 w-4 text-emeraldBrand" />
              </a>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
