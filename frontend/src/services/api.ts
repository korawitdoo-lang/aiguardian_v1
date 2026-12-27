import type {
  AdminUserItem,
  AgentHistoryItem,
  ApprovalItem,
  AssetItem,
  AuditLogItem,
  KBDocumentItem,
  KBSearchResultItem,
  RoleSummaryItem,
  ScanScopeItem,
  SecurityEventItem,
  SettingItem,
  TicketItem,
  UserProfile,
} from '../types';

const API_BASE = '/api/v1';
const CSRF_COOKIE_NAME =
  (import.meta as { env?: Record<string, string | undefined> }).env?.VITE_CSRF_COOKIE_NAME ||
  'std_guardian_csrf';

let csrfTokenCache = '';
let unauthorizedHandler: (() => void) | null = null;

function readCookie(name: string): string {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : '';
}

export function setCsrfToken(token: string) {
  csrfTokenCache = token;
}

export function getCsrfToken(): string {
  return csrfTokenCache || readCookie(CSRF_COOKIE_NAME);
}

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers.set('X-CSRF-Token', csrf);
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (!res.ok) {
    if (
      res.status === 401 &&
      unauthorizedHandler &&
      !path.startsWith('/auth/login') &&
      path !== '/auth/me'
    ) {
      csrfTokenCache = '';
      unauthorizedHandler();
    }
    let detail = `Request failed (${res.status})`;
    try {
      const data = (await res.json()) as { detail?: string | Array<{ msg?: string }> };
      if (typeof data.detail === 'string') {
        detail = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0 && data.detail[0]?.msg) {
        detail = data.detail.map((d) => d.msg).join(', ');
      }
    } catch {
      // ignore non-JSON errors
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export interface LoginOutcome {
  user: UserProfile | null;
  mfaRequired: boolean;
  mfaChallengeToken: string | null;
}

export const api = {
  healthReady: () =>
    request<{ status: string; environment: string; checks: { database: string; scanner_mode: string } }>(
      '/health/ready',
    ),
  login: async (email: string, password: string): Promise<LoginOutcome> => {
    const data = await request<{
      user: UserProfile | null;
      csrf_token: string | null;
      mfa_required?: boolean;
      mfa_challenge_token?: string | null;
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    if (data.mfa_required && data.mfa_challenge_token) {
      return { user: null, mfaRequired: true, mfaChallengeToken: data.mfa_challenge_token };
    }
    if (data.csrf_token) {
      setCsrfToken(data.csrf_token);
    }
    return { user: data.user, mfaRequired: false, mfaChallengeToken: null };
  },
  loginMfa: async (mfaChallengeToken: string, code: string): Promise<UserProfile> => {
    const data = await request<{ user: UserProfile; csrf_token: string }>('/auth/login/mfa', {
      method: 'POST',
      body: JSON.stringify({ mfa_challenge_token: mfaChallengeToken, code }),
    });
    setCsrfToken(data.csrf_token);
    return data.user;
  },
  logout: () => request<{ status: string }>('/auth/logout', { method: 'POST' }),
  me: () => request<UserProfile>('/auth/me'),

  // Approvals
  listApprovals: (status?: string) =>
    request<ApprovalItem[]>(status ? `/approvals?status=${encodeURIComponent(status)}` : '/approvals'),
  approve: (approvalId: string, expectedSha: string, note?: string, mfaCode?: string) =>
    request<{ approval: ApprovalItem; execution_nonce: string | null }>(
      `/approvals/${approvalId}/approve`,
      {
        method: 'POST',
        body: JSON.stringify({
          expected_payload_sha256: expectedSha,
          note: note || undefined,
          mfa_code: mfaCode || undefined,
        }),
      },
    ),
  reject: (approvalId: string, rejectionReason: string) =>
    request<ApprovalItem>(`/approvals/${approvalId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ rejection_reason: rejectionReason }),
    }),
  revise: (approvalId: string, note: string) =>
    request<ApprovalItem>(`/approvals/${approvalId}/revise`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),

  // Audit
  listAuditLogs: () => request<AuditLogItem[]>('/admin/audit-logs'),
  verifyAuditChain: () =>
    request<{ valid: boolean; checked: number; broken_at_id: number | null; reason: string | null }>(
      '/admin/audit-logs/verify-chain',
    ),

  // Dashboard
  dashboardSummary: () =>
    request<{
      total_it_assets: number;
      open_tickets: number;
      resolved_tickets: number;
      security_alerts: number;
      critical_vulnerabilities: number;
      active_agents: number;
      pending_approvals: number;
      completed_agent_tasks: number;
      failed_agent_tasks: number;
      system_health: string;
      database_status: string;
      environment: string;
    }>('/dashboard/summary'),
  dashboardCharts: () =>
    request<{
      security_risk_distribution: { name: string; value: number }[];
      ticket_status_breakdown: { name: string; value: number }[];
    }>('/dashboard/charts'),

  // Users & Roles
  listUsers: () => request<AdminUserItem[]>('/admin/users'),
  createUser: (payload: {
    employee_id: string;
    employee_name: string;
    department: string;
    position: string;
    email: string;
    password: string;
    role_code: string;
  }) =>
    request<AdminUserItem>('/admin/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateUser: (
    userId: number,
    payload: {
      employee_name?: string;
      department?: string;
      position?: string;
      role_code?: string;
      account_status?: 'active' | 'inactive' | 'locked' | 'pending';
    },
  ) =>
    request<AdminUserItem>(`/admin/users/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  listRoles: () => request<RoleSummaryItem[]>('/admin/roles'),

  // Assets & QR
  listAssets: () => request<AssetItem[]>('/assets'),
  createAsset: (payload: {
    asset_id?: string;
    asset_name: string;
    asset_type: string;
    brand?: string;
    model?: string;
    serial_number: string;
    ip_address?: string;
    mac_address?: string;
    department: string;
    asset_status?: string;
    qr_code?: string;
  }) =>
    request<AssetItem>('/assets', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAsset: (assetId: string, payload: Record<string, unknown>) =>
    request<AssetItem>(`/assets/${encodeURIComponent(assetId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  qrLookup: (code: string) =>
    request<AssetItem>('/qr/lookup', { method: 'POST', body: JSON.stringify({ code }) }),

  // Tickets
  listTickets: () => request<TicketItem[]>('/tickets'),
  createTicket: (payload: {
    department: string;
    problem_category: string;
    description: string;
    priority: 'low' | 'medium' | 'high' | 'critical';
  }) =>
    request<TicketItem>('/tickets', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateTicket: (
    ticketId: string,
    payload: {
      priority?: string;
      status?: string;
      resolution?: string;
      assigned_technician_id?: number | null;
    },
  ) =>
    request<TicketItem>(`/tickets/${encodeURIComponent(ticketId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Security & Scans
  listSecurityEvents: () => request<SecurityEventItem[]>('/security/events'),
  createSecurityEvent: (payload: {
    event_type: string;
    source: string;
    target: string;
    risk_level: 'Critical' | 'High' | 'Medium' | 'Low';
    recommended_action: string;
  }) =>
    request<SecurityEventItem>('/security/events', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listScanScopes: () => request<ScanScopeItem[]>('/security/scopes'),
  createScanScope: (payload: {
    scope_name: string;
    scanner_type: 'nmap' | 'owasp_zap';
    target_cidr_or_domain: string;
    exclusions?: string;
    valid_days: number;
  }) =>
    request<ScanScopeItem>('/security/scopes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  requestScan: (payload: {
    scan_scope_id: number;
    target: string;
    scanner_type: 'nmap' | 'owasp_zap';
  }) =>
    request<{ approval_id: string; payload_sha256: string; status: string }>('/security/scans/request', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  importNmapXml: (content: string) =>
    request<{ imported_count: number; event_ids: string[] }>('/security/scans/import', {
      method: 'POST',
      body: JSON.stringify({ format: 'nmap_xml', content }),
    }),

  // Knowledge Base (RAG)
  listKbDocuments: () => request<KBDocumentItem[]>('/kb/documents'),
  createKbDocument: (payload: {
    title: string;
    category: string;
    file_name: string;
    content: string;
    min_role_code: string;
    department_scope: string;
  }) =>
    request<KBDocumentItem>('/kb/documents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  searchKb: (query: string, topK = 5) =>
    request<KBSearchResultItem[]>('/kb/search', {
      method: 'POST',
      body: JSON.stringify({ query, top_k: topK }),
    }),

  // Reports
  itReport: () =>
    request<{
      report_type: string;
      assets_total: number;
      tickets_total: number;
      tickets_open: number;
      tickets_resolved: number;
    }>('/reports/it'),
  securityReport: () =>
    request<{
      report_type: string;
      total_events: number;
      by_risk_level: Record<string, number>;
    }>('/reports/security'),
  exportReportUrl: (reportType: 'tickets' | 'assets' | 'security') =>
    `${API_BASE}/reports/export?report_type=${reportType}`,

  // Settings
  listSettings: () => request<SettingItem[]>('/admin/settings'),
  upsertSetting: (
    settingKey: string,
    payload: { value: string; is_secret: boolean; description?: string },
  ) =>
    request<SettingItem>(`/admin/settings/${encodeURIComponent(settingKey)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  // Chat & Orchestrator
  createChatSession: (title = 'New Conversation', language: 'th' | 'en' = 'th') =>
    request<{ session_uuid: string; title: string; language: string; created_at: string; updated_at: string }>(
      '/chat/sessions',
      {
        method: 'POST',
        body: JSON.stringify({ title, language }),
      },
    ),
  listChatSessions: () =>
    request<{ session_uuid: string; title: string; language: string; created_at: string; updated_at: string }[]>(
      '/chat/sessions',
    ),
  getChatMessages: (sessionUuid: string) =>
    request<
      {
        id: number;
        sender_type: 'user' | 'assistant' | 'system';
        content: string;
        selected_agent: string | null;
        metadata_json: Record<string, unknown> | null;
        created_at: string;
      }[]
    >(`/chat/sessions/${sessionUuid}/messages`),
  sendChatMessage: (sessionUuid: string, content: string, allowExternalGeneral = false) =>
    request<{
      execution_uuid: string;
      selected_agent: string;
      status: string;
      risk_level: string;
      reply_text: string;
      tools_used: string[];
      approval_id: string | null;
      blocked_by_guardrail: boolean;
      data_source: string;
      external_api_called: boolean;
      link_to: string | null;
    }>(`/chat/sessions/${sessionUuid}/messages`, {
      method: 'POST',
      body: JSON.stringify({ content, allow_external_general: allowExternalGeneral }),
    }),
  listAgentHistory: () => request<AgentHistoryItem[]>('/agents/history'),
};
