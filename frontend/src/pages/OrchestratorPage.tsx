import React, { useEffect, useState } from 'react';
import { ArrowRight, Cpu, ServerCog, Shield, ShieldCheck } from 'lucide-react';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import type { AgentHistoryItem } from '../types';

const AGENTS = [
  {
    name: 'AI Orchestrator',
    code: 'ai_orchestrator',
    icon: Cpu,
    desc: 'รับคำสั่ง วิเคราะห์เจตนา แบ่งขั้นตอน เลือก Agent ตรวจความเสี่ยง ส่งขออนุมัติ และบันทึก Audit Log',
    perms: 'Coordinate Only — ไม่มีสิทธิ์อนุมัติงานแทน Project Owner',
    status: 'active',
  },
  {
    name: 'IT Operations Agent',
    code: 'it_ops_agent',
    icon: ServerCog,
    desc: 'รวม Helpdesk, Tickets, IT Assets, QR Lookup, Knowledge Base, RAG Search, Troubleshooting และ IT Report',
    perms: 'IT Ops Tools Only (ACL enforced by Backend)',
    status: 'active',
  },
  {
    name: 'Security Agent',
    code: 'security_agent',
    icon: Shield,
    desc: 'วิเคราะห์ Security Events, Vulnerability Scans, Network Security, Patch Status, Anomaly และ Security Report',
    perms: 'Security Tools Only (Nmap/ZAP requires Scope + Approval)',
    status: 'active',
  },
];

export const OrchestratorPage: React.FC = () => {
  const [runs, setRuns] = useState<AgentHistoryItem[]>([]);

  useEffect(() => {
    api.listAgentHistory().then((data) => setRuns(data.slice(0, 8))).catch(() => undefined);
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Orchestrator"
        subtitle="ศูนย์กลางควบคุม Multi-Agent Architecture จากข้อมูลการทำงานจริงใน PostgreSQL"
        badge={<StatusBadge value="active" label="Live Database" />}
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {AGENTS.map((ag) => {
          const Icon = ag.icon;
          return (
            <div key={ag.code} className="ent-card p-5">
              <div className="flex items-center justify-between">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-cyanBrand/15 text-cyanBrand-dark dark:text-cyanBrand">
                  <Icon className="h-5 w-5" />
                </div>
                <StatusBadge value={ag.status} />
              </div>
              <h3 className="mt-3 text-base font-bold text-navy dark:text-white">{ag.name}</h3>
              <p className="font-mono text-[11px] text-slate-400">{ag.code}</p>
              <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{ag.desc}</p>
              <div className="mt-4 flex items-start gap-2 rounded-lg bg-slate-50 p-2.5 text-[11px] text-slate-600 dark:bg-navy-dark dark:text-slate-300">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emeraldBrand" />
                <span>{ag.perms}</span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="ent-card p-5">
        <h3 className="mb-3 text-sm font-bold text-navy dark:text-white">Routing Flow Pipeline</h3>
        <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
          {['User Input', 'Prompt Guard & PII Mask', 'Orchestrator Router', 'Least-Privilege Agent', 'Backend RBAC Check', 'HITL Approval Gate', 'Tool Execution & Audit'].map(
            (step, idx, arr) => (
              <React.Fragment key={step}>
                <span className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-navy dark:border-slate-700 dark:bg-navy-dark dark:text-slate-100">
                  {step}
                </span>
                {idx < arr.length - 1 && <ArrowRight className="h-4 w-4 text-cyanBrand" />}
              </React.Fragment>
            ),
          )}
        </div>
      </div>

      <div className="ent-card p-5">
        <h3 className="mb-3 text-sm font-bold text-navy dark:text-white">Recent Orchestrator Plans ({runs.length})</h3>
        {runs.length === 0 ? (
          <p className="text-xs text-slate-500">ยังไม่มีประวัติการทำงานของ Agent ในฐานข้อมูล</p>
        ) : (
          <div className="space-y-2.5">
            {runs.map((r) => (
              <div
                key={r.execution_uuid}
                className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-700 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <p className="font-semibold text-navy dark:text-white">
                    {r.execution_uuid.slice(0, 8)} · <span className="font-mono text-cyanBrand-dark dark:text-cyanBrand">{r.selected_agent}</span>
                  </p>
                  <p className="mt-0.5 text-slate-600 dark:text-slate-300">{r.orchestrator_plan}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={r.risk_level} />
                  <StatusBadge value={r.status} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
