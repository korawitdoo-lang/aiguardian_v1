import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import type { AgentHistoryItem } from '../types';

const columns: Column<AgentHistoryItem>[] = [
  { key: 'execution_uuid', header: 'Execution ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.execution_uuid.slice(0, 10)}</span> },
  { key: 'started_at', header: 'Timestamp', render: (r) => <span className="font-mono text-xs">{new Date(r.started_at).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })}</span> },
  { key: 'selected_agent', header: 'Agent', render: (r) => <span className="font-mono text-xs text-cyanBrand-dark dark:text-cyanBrand">{r.selected_agent}</span> },
  { key: 'orchestrator_plan', header: 'Execution Plan', className: 'max-w-sm' },
  { key: 'tools', header: 'Tools Invoked', render: (r) => <span className="font-mono text-xs">{r.tools.join(', ') || '-'}</span> },
  { key: 'risk_level', header: 'Risk', render: (r) => <StatusBadge value={r.risk_level} /> },
  { key: 'status', header: 'Status', render: (r) => <StatusBadge value={r.status} /> },
];

export const AgentHistoryPage: React.FC = () => {
  const [rows, setRows] = useState<AgentHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  const loadHistory = async () => {
    setLoading(true);
    try {
      setRows(await api.listAgentHistory());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHistory();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Agent Execution History"
        subtitle="ประวัติการทำงานจริงของ AI Orchestrator และ Agents จาก PostgreSQL"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <button type="button" onClick={() => void loadHistory()} className="ent-btn-secondary">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            รีเฟรช
          </button>
        }
      />
      <DataTable
        columns={columns}
        data={rows}
        searchPlaceholder="ค้นหา Execution ID, Agent, Tool..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มีประวัติการทำงานของ Agent'}
      />
    </div>
  );
};
