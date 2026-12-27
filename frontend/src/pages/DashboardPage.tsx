import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  CheckSquare,
  Cpu,
  HardDrive,
  HeartPulse,
  RefreshCw,
  ShieldAlert,
  Ticket,
  XCircle,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { KpiCard } from '../components/KpiCard';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { ApprovalItem } from '../types';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { syncCounts } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [kpis, setKpis] = useState({
    totalAssets: 0,
    openTickets: 0,
    resolvedTickets: 0,
    securityAlerts: 0,
    criticalVulnerabilities: 0,
    activeAgents: 3,
    pendingApprovals: 0,
    completedAgentTasks: 0,
    failedAgentTasks: 0,
    systemHealth: 'Loading...',
  });
  const [ticketBreakdown, setTicketBreakdown] = useState<{ status: string; count: number }[]>([]);
  const [secDist, setSecDist] = useState<{ name: string; value: number; color: string }[]>([]);
  const [pendingList, setPendingList] = useState<ApprovalItem[]>([]);

  const loadAll = async () => {
    setLoading(true);
    setError('');
    try {
      const [summary, charts, approvals] = await Promise.all([
        api.dashboardSummary(),
        api.dashboardCharts(),
        api.listApprovals('Pending').catch(() => [] as ApprovalItem[]),
      ]);
      setKpis({
        totalAssets: summary.total_it_assets,
        openTickets: summary.open_tickets,
        resolvedTickets: summary.resolved_tickets,
        securityAlerts: summary.security_alerts,
        criticalVulnerabilities: summary.critical_vulnerabilities,
        activeAgents: summary.active_agents,
        pendingApprovals: summary.pending_approvals,
        completedAgentTasks: summary.completed_agent_tasks,
        failedAgentTasks: summary.failed_agent_tasks,
        systemHealth: summary.system_health === 'healthy' ? 'Healthy' : 'Degraded',
      });
      const colors: Record<string, string> = {
        Critical: '#DC3545',
        High: '#F0A43A',
        Medium: '#21C6D7',
        Low: '#159D79',
      };
      setSecDist(
        charts.security_risk_distribution.map((item) => ({
          ...item,
          color: colors[item.name] || '#64748b',
        })),
      );
      setTicketBreakdown(
        charts.ticket_status_breakdown.map((item) => ({ status: item.name, count: item.value })),
      );
      setPendingList(approvals.slice(0, 3));
      syncCounts(summary.pending_approvals, summary.open_tickets);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ไม่สามารถโหลดข้อมูล Dashboard ได้');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Main Dashboard"
        subtitle="ข้อมูลจริงแบบเรียลไทม์จากฐานข้อมูล PostgreSQL"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadAll()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            <button type="button" onClick={() => navigate('/chat')} className="ent-btn-secondary">
              <Bot className="h-4 w-4 text-cyanBrand-dark dark:text-cyanBrand" />
              เปิด AI Chatbot
            </button>
            <button type="button" onClick={() => navigate('/approvals')} className="ent-btn-emerald">
              <CheckSquare className="h-4 w-4" />
              ศูนย์อนุมัติ ({kpis.pendingApprovals})
            </button>
          </>
        }
      />

      {error && (
        <div className="rounded-lg border border-dangerBrand/40 bg-dangerBrand/10 px-4 py-2.5 text-xs text-dangerBrand">
          {error}
        </div>
      )}

      {/* 10 Required Dashboard KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard label="Total IT Assets" value={kpis.totalAssets} icon={HardDrive} tone="navy" onClick={() => navigate('/assets')} />
        <KpiCard label="Open Tickets" value={kpis.openTickets} icon={Ticket} tone="warning" onClick={() => navigate('/helpdesk')} />
        <KpiCard label="Resolved Tickets" value={kpis.resolvedTickets} icon={CheckCircle2} tone="emerald" onClick={() => navigate('/helpdesk')} />
        <KpiCard label="Security Alerts" value={kpis.securityAlerts} icon={ShieldAlert} tone="warning" onClick={() => navigate('/security')} />
        <KpiCard label="Critical Vulnerabilities" value={kpis.criticalVulnerabilities} icon={AlertTriangle} tone="danger" onClick={() => navigate('/security/vulnerabilities')} />
        <KpiCard label="Active Agents" value={kpis.activeAgents} icon={Cpu} tone="cyan" hint="Orchestrator, IT Ops, Security" onClick={() => navigate('/orchestrator')} />
        <KpiCard
          label="Pending Approvals"
          value={kpis.pendingApprovals}
          icon={CheckSquare}
          tone="warning"
          highlight={kpis.pendingApprovals > 0}
          hint="รอ Project Owner อนุมัติ"
          onClick={() => navigate('/approvals')}
        />
        <KpiCard label="Completed Agent Tasks" value={kpis.completedAgentTasks} icon={Activity} tone="emerald" onClick={() => navigate('/agents/history')} />
        <KpiCard label="Failed Agent Tasks" value={kpis.failedAgentTasks} icon={XCircle} tone="danger" onClick={() => navigate('/agents/history')} />
        <KpiCard label="System Health" value={kpis.systemHealth} icon={HeartPulse} tone={kpis.systemHealth === 'Healthy' ? 'emerald' : 'warning'} hint="API / PostgreSQL / Guardrails" />
      </div>

      {/* Prominent Human Approval Banner */}
      <div className="ent-card border-warningBrand/50 bg-gradient-to-r from-warningBrand/10 via-white to-white p-5 dark:from-warningBrand/15 dark:via-navy-surface dark:to-navy-surface">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-navy dark:text-white">
              <CheckSquare className="h-5 w-5 text-warningBrand" />
              Human Approval Center — มีคำขอรออนุมัติ {kpis.pendingApprovals} รายการ
            </h2>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
              AI ไม่สามารถเปลี่ยนสถานะ Pending → Approved หรือสแกนระบบจริงได้เอง ต้องได้รับการตรวจสอบและอนุมัติจาก Project Owner เท่านั้น
            </p>
          </div>
          <button type="button" onClick={() => navigate('/approvals')} className="ent-btn-primary shrink-0">
            ตรวจสอบคำขอทั้งหมด
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>

        {pendingList.length > 0 && (
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
            {pendingList.map((item) => (
              <div
                key={item.approval_id}
                onClick={() => navigate('/approvals')}
                className="cursor-pointer rounded-lg border border-slate-200 bg-white p-3.5 transition hover:border-warningBrand dark:border-slate-700 dark:bg-navy-dark"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-semibold text-slate-500">{item.approval_id}</span>
                  <StatusBadge value={item.risk_level} />
                </div>
                <p className="mt-2 line-clamp-2 text-xs font-medium text-navy dark:text-slate-100">
                  {item.action_description}
                </p>
                <p className="mt-1.5 text-[11px] text-slate-500">Agent: {item.requested_agent}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Interactive Charts from PostgreSQL */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="ent-card p-5 lg:col-span-2">
          <h3 className="text-sm font-bold text-navy dark:text-white">IT Ticket Status Breakdown</h3>
          <p className="mb-4 text-xs text-slate-500">จำนวนใบแจ้งปัญหาแยกตามสถานะจากฐานข้อมูลจริง</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ticketBreakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                <XAxis dataKey="status" tick={{ fontSize: 12 }} stroke="#64748b" />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#64748b" />
                <Tooltip />
                <Bar dataKey="count" name="Tickets" fill="#159D79" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="ent-card p-5">
          <h3 className="text-sm font-bold text-navy dark:text-white">Security Risk Distribution</h3>
          <p className="mb-4 text-xs text-slate-500">จำแนกตามระดับความเสี่ยงจากฐานข้อมูลจริง</p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={secDist} dataKey="value" nameKey="name" innerRadius={50} outerRadius={78} paddingAngle={3}>
                  {secDist.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
            {secDist.map((item) => (
              <div key={item.name} className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5 dark:bg-navy-dark">
                <span className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                  {item.name}
                </span>
                <span className="font-bold">{item.value}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
