export type RiskLevel = 'Low' | 'Medium' | 'High' | 'Critical';

export type ApprovalStatus =
  | 'Pending'
  | 'Approved'
  | 'Rejected'
  | 'Revision Required'
  | 'Executing'
  | 'Completed'
  | 'Failed'
  | 'Expired';

export interface UserProfile {
  id: number;
  employee_id: string;
  employee_name: string;
  department: string;
  position: string;
  email: string;
  role_code: string;
  account_status: string;
  mfa_enabled: boolean;
  permissions: string[];
}

export interface AdminUserItem {
  id: number;
  employee_id: string;
  employee_name: string;
  department: string;
  position: string;
  email: string;
  role_code: string;
  account_status: string;
  mfa_enabled: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface RoleSummaryItem {
  code: string;
  name: string;
  description: string | null;
  is_system: boolean;
  permissions: string[];
  user_count: number;
}

export interface AssetItem {
  id: number;
  asset_id: string;
  asset_name: string;
  asset_type: string;
  brand: string;
  model: string;
  serial_number: string;
  ip_address: string | null;
  mac_address: string | null;
  department: string;
  responsible_employee_id: number | null;
  asset_status: string;
  qr_code: string;
  created_at: string;
  updated_at: string;
}

export interface TicketItem {
  id: number;
  ticket_id: string;
  requester_id: number;
  department: string;
  problem_category: string;
  description: string;
  priority: string;
  assigned_technician_id: number | null;
  status: string;
  resolution: string | null;
  created_date: string;
  closed_date: string | null;
  updated_at: string;
}

export interface SecurityEventItem {
  id: number;
  event_id: string;
  event_type: string;
  source: string;
  target: string;
  scan_scope_id: number | null;
  risk_level: RiskLevel;
  detection_date: string;
  scan_result_json: Record<string, unknown> | null;
  recommended_action: string;
  security_status: string;
}

export interface ScanScopeItem {
  id: number;
  scope_name: string;
  scanner_type: 'nmap' | 'owasp_zap';
  target_cidr_or_domain: string;
  exclusions: string | null;
  approved_by_id: number | null;
  is_active: boolean;
  valid_from: string;
  valid_until: string;
}

export interface KBDocumentItem {
  doc_uuid: string;
  title: string;
  category: string;
  file_name: string;
  min_role_code: string;
  department_scope: string;
  index_status: string;
  chunk_count: number;
  created_at: string;
}

export interface KBSearchResultItem {
  doc_uuid: string;
  title: string;
  category: string;
  min_role_code: string;
  chunk_index: number;
  snippet: string;
}

export interface SettingItem {
  setting_key: string;
  value: string;
  is_secret: boolean;
  is_configured: boolean;
  description: string | null;
  updated_at: string;
}

export interface AgentHistoryItem {
  id: number;
  execution_uuid: string;
  triggered_by_id: number | null;
  orchestrator_plan: string;
  selected_agent: string;
  status: string;
  risk_level: string;
  summary_output: string | null;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
  tools: string[];
}

export interface ApprovalHistoryItem {
  id: number;
  actor_id: number | null;
  actor_agent: string | null;
  from_status: string | null;
  to_status: string;
  note: string | null;
  payload_sha256_snapshot: string;
  created_at: string;
}

export interface ApprovalItem {
  approval_id: string;
  request_id: string;
  requested_by_id: number;
  requested_agent: string;
  tool_name: string;
  action_description: string;
  canonical_payload_json: string;
  payload_sha256: string;
  rationale: string;
  risk_level: RiskLevel;
  impact_summary: string;
  before_state_json: Record<string, unknown> | null;
  after_state_json: Record<string, unknown> | null;
  approval_status: ApprovalStatus;
  approved_by_id: number | null;
  approval_date: string | null;
  rejection_reason: string | null;
  execution_result_json: Record<string, unknown> | null;
  expires_at: string;
  created_at: string;
  updated_at: string;
  history: ApprovalHistoryItem[];
}

export interface AuditLogItem {
  id: number;
  event_uuid: string;
  actor_id: number | null;
  actor_role: string | null;
  actor_agent: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  outcome: 'success' | 'denied' | 'failed';
  request_id: string | null;
  ip_address: string | null;
  details_sanitized_json: Record<string, unknown> | null;
  prev_hash: string;
  record_hash: string;
  created_at: string;
}
