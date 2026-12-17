export type SystemRole = 'admin' | 'team_lead' | 'developer' | 'viewer';

export interface User {
  id: string;
  name: string;
  email: string;
  role: SystemRole;
  is_active: boolean;
  is_verified: boolean;
  email_verified_at?: string | null;
  last_login_at?: string | null;
  created_at: string;
}

export interface SetupStatus {
  admin_exists: boolean;
  allow_public_registration: boolean;
}

export interface RegisterResult {
  message: string;
  email: string;
  requires_verification: boolean;
  dev_verification_url?: string | null;
}

export interface Invitation {
  id: string;
  workspace_id?: string | null;
  invited_by?: string | null;
  full_name: string;
  email: string;
  role: SystemRole;
  status: 'pending' | 'accepted' | 'revoked' | 'expired';
  expires_at: string;
  accepted_at?: string | null;
  revoked_at?: string | null;
  created_at: string;
  dev_invitation_url?: string | null;
}

export interface InvitationValidation {
  valid: boolean;
  full_name: string;
  email: string;
  role: SystemRole;
  workspace_name?: string | null;
  expires_at: string;
}

export interface AdminUser {
  id: string;
  name: string;
  email: string;
  role: SystemRole;
  is_active: boolean;
  is_verified: boolean;
  email_verified_at?: string | null;
  last_login_at?: string | null;
  created_at: string;
  workspaces_count: number;
}

export interface AdminUsersPage {
  items: AdminUser[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminAuditLogEntry {
  id: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  metadata?: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminUserSessionEntry {
  id: string;
  created_at: string;
  last_seen_at?: string | null;
  expires_at: string;
  revoked_at?: string | null;
  ip_address?: string | null;
  user_agent?: string | null;
}

export interface AdminUserActivity {
  user: AdminUser;
  audit_logs: AdminAuditLogEntry[];
  sessions: AdminUserSessionEntry[];
}

export interface RegistrationSettings {
  allow_public_registration: boolean;
  updated_at?: string | null;
}

export interface Workspace {
  id: string;
  name: string;
  hindsight_bank_id: string;
  description?: string | null;
  created_at: string;
  role?: string | null;
}

export interface WorkspaceMember {
  id: string;
  workspace_id: string;
  user_id: string;
  user_name: string;
  user_email: string;
  role: 'admin' | 'reviewer' | 'developer';
  created_at: string;
}

export interface Repository {
  id: string;
  workspace_id: string;
  name: string;
  language: string;
  repository_url?: string | null;
  created_at: string;
}

export interface FeedbackSummary {
  id: string;
  decision: 'accepted' | 'rejected' | 'corrected' | 'confirmation_requested';
  reason?: string | null;
  corrected_content?: string | null;
  is_verified: boolean;
  confirmation_requested: boolean;
  created_at: string;
  memory_retained?: boolean;
  memory_reference?: string | null;
  memory_warning?: string | null;
}

export interface ReviewFinding {
  id: string;
  review_id: string;
  title: string;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'informational';
  category: string;
  file_name: string;
  line_number?: number | null;
  explanation: string;
  suggested_fix?: string | null;
  evidence?: string | null;
  relevant_convention?: string | null;
  memory_reference?: string | null;
  source_type: 'static_analysis' | 'team_memory' | 'general_ai' | 'hybrid';
  confidence: number;
  confidence_note: string;
  is_static_verified: boolean;
  created_at: string;
  feedback_entries: FeedbackSummary[];
}

export interface RecalledMemory {
  id: string;
  text: string;
  type: string;
  context?: string | null;
  metadata?: Record<string, string>;
  tags?: string[];
  mentioned_at?: string | null;
}

export interface Review {
  id: string;
  repository_id: string;
  submitted_by?: string | null;
  code_hash: string;
  commit_hash?: string | null;
  file_name: string;
  submission_type: 'snippet' | 'upload' | 'diff';
  source_code: string;
  review_status: string;
  summary?: string | null;
  memory_status: string;
  memory_warning?: string | null;
  llm_status: string;
  recalled_memories?: RecalledMemory[] | null;
  static_analysis_raw?: Record<string, unknown> | null;
  latency_ms?: number | null;
  is_demo: boolean;
  created_at: string;
  findings: ReviewFinding[];
}

export interface ReviewListItem {
  id: string;
  repository_id: string;
  file_name: string;
  submission_type: string;
  review_status: string;
  memory_status: string;
  llm_status: string;
  findings_count: number;
  is_demo: boolean;
  created_at: string;
}

export interface ReplayFinding {
  title: string;
  severity: string;
  category: string;
  file_name: string;
  line_number?: number | null;
  explanation: string;
  suggested_fix?: string | null;
  evidence?: string | null;
  relevant_convention?: string | null;
  memory_reference?: string | null;
  source_type: string;
  confidence: number;
  is_static_verified: boolean;
}

export interface ReplayComparison {
  id: string;
  review_id: string;
  baseline_result: {
    mode: string;
    llm_status: string;
    model: string;
    warning?: string | null;
    summary: string;
    latency_ms: number;
    findings: ReplayFinding[];
  };
  memory_result: {
    mode: string;
    memory_status: string;
    memory_warning?: string | null;
    llm_status: string;
    model: string;
    warning?: string | null;
    summary: string;
    latency_ms: number;
    recalled_memories: RecalledMemory[];
    active_conventions_used: Array<{ id: string; title: string; topic: string }>;
    findings: ReplayFinding[];
  };
  comparison_summary: {
    baseline_findings_count: number;
    memory_findings_count: number;
    recommendations_added_count: number;
    recommendations_changed_count: number;
    team_aligned_recommendations_count: number;
    recalled_memories_count: number;
    active_conventions_count: number;
    recommendations_added: Array<{
      title: string;
      severity: string;
      category: string;
      line_number?: number | null;
      relevant_convention?: string | null;
      memory_reference?: string | null;
      why_changed: string;
    }>;
    recommendations_changed: Array<{
      title: string;
      baseline_severity: string;
      memory_severity: string;
      relevant_convention?: string | null;
      memory_reference?: string | null;
      why_changed: string;
    }>;
    baseline_only: Array<{ title: string; severity: string }>;
    unchanged_count: number;
  };
  created_at: string;
}

export interface ConventionVersion {
  id: string;
  convention_id: string;
  version: number;
  previous_version?: number | null;
  title_snapshot?: string | null;
  description_snapshot?: string | null;
  change_reason?: string | null;
  status: string;
  created_at: string;
}

export interface TeamConvention {
  id: string;
  workspace_id: string;
  repository_id?: string | null;
  title: string;
  description: string;
  topic: string;
  language: string;
  status: 'active' | 'proposed' | 'superseded' | 'archived' | 'conflicting';
  source: string;
  approved_by?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  versions: ConventionVersion[];
}

export interface MemoryEvent {
  id: string;
  workspace_id: string;
  review_id?: string | null;
  event_type: string;
  hindsight_reference?: string | null;
  status: string;
  error_message?: string | null;
  payload_summary?: Record<string, unknown> | null;
  created_at: string;
}

export interface AnalyticsOverview {
  total_reviews: number;
  total_repositories: number;
  total_findings: number;
  team_conventions_count: number;
  total_conventions_all_statuses: number;
  accepted_feedback_count: number;
  rejected_feedback_count: number;
  corrected_feedback_count: number;
  findings_by_severity: Array<{ severity: string; count: number }>;
  recurring_issues: Array<{ category: string; count: number }>;
  recent_reviews: Array<{
    id: string;
    repository_name: string;
    file_name: string;
    review_status: string;
    memory_status: string;
    llm_status: string;
    is_demo: boolean;
    created_at: string;
  }>;
  memory_learning_activity: Array<{
    id: string;
    event_type: string;
    status: string;
    hindsight_reference?: string | null;
    error_message?: string | null;
    payload_summary?: Record<string, unknown> | null;
    created_at: string;
  }>;
}

export interface HealthStatus {
  status: string;
  app: string;
  database_connected: boolean;
  hindsight_configured: boolean;
  hindsight_base_url: string;
  llm_configured: boolean;
  llm_provider: string;
  llm_model: string;
}
