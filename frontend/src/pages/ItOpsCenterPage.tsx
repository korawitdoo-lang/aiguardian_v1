import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen, HardDrive, QrCode, ServerCog, Ticket } from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const ItOpsCenterPage: React.FC = () => {
  const navigate = useNavigate();
  const [counts, setCounts] = useState({ assets: 0, openTickets: 0, kbDocs: 0 });

  useEffect(() => {
    Promise.all([
      api.dashboardSummary().catch(() => null),
      api.listKbDocuments().catch(() => []),
    ]).then(([summary, docs]) => {
      setCounts({
        assets: summary?.total_it_assets ?? 0,
        openTickets: summary?.open_tickets ?? 0,
        kbDocs: docs.length,
      });
    });
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="IT Operations Center"
        subtitle="ศูนย์รวมงานปฏิบัติการ IT จากฐานข้อมูลจริง ภายใต้ IT Operations Agent"
        badge={<StatusBadge value="active" label="Live Database" />}
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total IT Assets" value={counts.assets} icon={HardDrive} tone="navy" onClick={() => navigate('/assets')} />
        <KpiCard label="Open Tickets" value={counts.openTickets} icon={Ticket} tone="warning" onClick={() => navigate('/helpdesk')} />
        <KpiCard label="KB Documents (RAG)" value={counts.kbDocs} icon={BookOpen} tone="cyan" onClick={() => navigate('/knowledge-base')} />
        <KpiCard label="QR Asset Scanner" value="Ready" icon={QrCode} tone="emerald" onClick={() => navigate('/qr-scanner')} />
      </div>

      <div className="ent-card p-5">
        <h3 className="flex items-center gap-2 text-sm font-bold text-navy dark:text-white">
          <ServerCog className="h-4 w-4 text-emeraldBrand" />
          โมดูลที่รวมอยู่ใน IT Operations Agent
        </h3>
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { name: 'IT Helpdesk & Tickets', desc: 'รับแจ้งปัญหา จำแนกประเภท และติดตามสถานะ', to: '/helpdesk' },
            { name: 'IT Asset Management', desc: 'ทะเบียนทรัพย์สิน Serial / IP / MAC / ผู้รับผิดชอบ', to: '/assets' },
            { name: 'QR Code Asset Scanner', desc: 'สแกนตรวจสอบทรัพย์สินผ่านกล้อง Browser', to: '/qr-scanner' },
            { name: 'Knowledge Base & RAG', desc: 'ค้นหาคู่มือ IT พร้อมสิทธิ์เข้าถึง ACL', to: '/knowledge-base' },
          ].map((m) => (
            <button
              key={m.to}
              type="button"
              onClick={() => navigate(m.to)}
              className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-left transition hover:border-cyanBrand dark:border-slate-700 dark:bg-navy-dark"
            >
              <p className="text-sm font-semibold text-navy dark:text-white">{m.name}</p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{m.desc}</p>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
