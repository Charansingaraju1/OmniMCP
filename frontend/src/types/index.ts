export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string;
  color: string;
  default_write_policy: "read_only" | "approval_required";
  allowed_risk_levels: string[];
  connection_count: number;
  tool_count: number;
  created_at: string;
  updated_at: string;
}

export interface Provider {
  id: string;
  name: string;
  category: string;
  integration_type: "native" | "external_mcp" | "custom_mcp";
  implementation_status: "working_mock" | "working_native" | "working_mcp" | "planned";
  auth_method: string;
  description: string;
  capabilities: string[];
  rate_limit_note: string;
  is_mock: boolean;
  supports_multi_account: boolean;
  docs_url: string;
  connection_count: number;
}

export interface Connection {
  id: string;
  provider_id: string;
  provider_name: string;
  workspace_id: string;
  workspace_name: string;
  display_name: string;
  account_alias: string;
  account_identity: string;
  integration_type: "native" | "external_mcp";
  transport_type: "native" | "stdio" | "streamable_http";
  credential_ref: string;
  has_credential: boolean;
  auth_method: string;
  auth_state: string;
  status: "healthy" | "warning" | "expired" | "error" | "disabled";
  enabled: boolean;
  is_mock: boolean;
  permission_mode: "read_only" | "approval_required";
  granted_permissions: string[];
  config_json: Record<string, unknown>;
  user_approved_command: boolean;
  last_health_message: string;
  tool_count: number;
  created_at: string;
  updated_at: string;
  last_successful_at: string | null;
}

export interface ToolItem {
  id: string;
  connection_id: string;
  connection_display_name: string;
  provider_id: string;
  account_alias: string;
  workspace_id: string;
  workspace_name: string;
  raw_tool_name: string;
  namespaced_name: string;
  description: string;
  input_schema: Record<string, unknown>;
  risk_level: "read" | "write" | "sensitive" | "destructive";
  requires_approval: boolean;
  enabled: boolean;
  is_mock: boolean;
  metadata_json: Record<string, unknown>;
  discovered_at: string;
}

export interface ApprovalRequest {
  id: string;
  connection_id: string;
  connection_label: string;
  tool_name: string;
  risk_level: string;
  redacted_params: Record<string, unknown>;
  params_hash: string;
  reason: string;
  requested_by: string;
  status: "pending" | "approved" | "denied" | "consumed" | "expired";
  created_at: string;
  decided_at: string | null;
  expires_at: string;
}

export interface ActivityLog {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  connection_id: string | null;
  connection_label: string;
  workspace_id: string | null;
  tool_name: string;
  status: "success" | "blocked" | "error" | "info";
  summary: string;
  metadata_json: Record<string, unknown>;
}

export interface UsageSummary {
  total_calls: number;
  ok_calls: number;
  error_calls: number;
  blocked_calls: number;
  avg_duration_ms: number;
  by_connection: Array<{ connection_id: string; label: string; calls: number; avg_duration_ms: number }>;
  by_provider: Array<{ provider_id: string; label: string; calls: number }>;
  by_workspace: Array<{ workspace_id: string; label: string; calls: number }>;
  recent_calls: Array<{
    id: string;
    timestamp: string;
    connection_id: string;
    connection_label: string;
    provider_id: string;
    tool_name: string;
    duration_ms: number;
    status: string;
  }>;
}

export interface Overview {
  total_connections: number;
  connected_providers: number;
  active_workspaces: number;
  healthy_connections: number;
  attention_connections: number;
  disabled_connections: number;
  available_tools: number;
  pending_approvals: number;
  total_recorded_calls: number;
  mock_connections: number;
  vault_backend: string;
  recent_activity: ActivityLog[];
  usage_by_provider: Array<{ provider_id: string; label: string; calls: number }>;
}

export interface AiClientConfig {
  id: string;
  name: string;
  config_path: string;
  resolved_path?: string;
  format: "json" | "toml";
  preferred_transport: "stdio" | "http";
  installed?: boolean;
  status: string;
  status_label: string;
  stdio_config: Record<string, unknown> | string;
  http_config: Record<string, unknown> | string | null;
  steps: string[];
}

export interface McpSetupInfo {
  server_name: string;
  tool_mode: string;
  http_endpoint: string;
  stdio_entrypoint: string;
  backend_dir: string;
  antigravity_config_path_global: string;
  antigravity_config_path_workspace: string;
  stdio_config: Record<string, unknown>;
  streamable_http_config: Record<string, unknown>;
  clients?: AiClientConfig[];
  auth_token_required: boolean;
  notes: string[];
}

export interface WorkflowTemplate {
  id: string;
  tag: string;
  title: string;
  summary: string;
  providers: string[];
  steps: string[];
  manual_handoffs: string[];
  safety_note: string;
  connected_providers: string[];
  missing_providers: string[];
  tagged_connections: Array<{
    id: string;
    display_name: string;
    provider_id: string;
    account_identity: string;
    status: string;
    is_primary?: boolean;
  }>;
  primary_fallbacks?: Array<{
    id: string;
    display_name: string;
    provider_id: string;
    account_identity: string;
    status: string;
    is_primary?: boolean;
  }>;
  ready_ratio: string;
}

export interface WorkflowsResponse {
  activity_tags: string[];
  workflows: WorkflowTemplate[];
}

export interface SettingsInfo {
  env: string;
  host: string;
  port: number;
  mcp_tool_mode: string;
  rate_limit_per_minute: number;
  approval_ttl_minutes: number;
  seed_demo_data: boolean;
  auth_token_configured: boolean;
  vault_probe: { ok: boolean; backend: string; error?: string };
  oauth_readiness: {
    google_oauth_enabled: boolean;
    reason: string;
    pkce_supported: boolean;
    refresh_supported?: boolean;
    redirect_uri?: string;
    default_gmail_scope: string;
    supported_google_providers?: string[];
  };
  db_location: string;
}

export interface CustomMcpPreview {
  name: string;
  account_alias: string;
  transport_type: "stdio" | "streamable_http";
  server_url?: string | null;
  command?: string | null;
  args: string[];
  env_refs: Record<string, string>;
  warnings: string[];
  valid: boolean;
  error?: string | null;
}

export interface DesktopPreferences {
  launcher_enabled: boolean;
  launcher_always_on_top: boolean;
  launcher_x: number | null;
  launcher_y: number | null;
  launcher_snap_edge: "none" | "left" | "right" | "top" | "bottom";
  window_width: number;
  window_height: number;
  window_maximized: boolean;
  launch_on_startup: boolean;
  start_minimized: boolean;
  close_to_background: boolean;
  reduced_motion: "system" | "on" | "off";
  map_node_positions: Record<string, { x: number; y: number }>;
}

export interface DesktopStatus {
  service: string;
  pid: number;
  host: string;
  port: number;
  url: string;
  mcp_http_url: string;
  uptime_seconds: number;
  pid_file: string;
  runtimes: {
    edge_app_window: boolean;
    chrome_app_window: boolean;
    cargo_installed: boolean;
    rustc_installed: boolean;
    pyinstaller_installed: boolean;
    tauri_build_ready: boolean;
    tkinter_available: boolean;
  };
}

export type ThemeMode = "light" | "dark" | "system";

/* Clean 8-page OmniMCP navigation (no separate Workspaces tab — organization lives in Connections) */
export type NavSection =
  | "overview"
  | "connections"
  | "mcp-servers"
  | "tools"
  | "permissions"
  | "logs"
  | "usage"
  | "settings";

export function connectionTags(conn: Connection): string[] {
  const raw = conn.config_json?.activity_tags;
  return Array.isArray(raw) ? raw.filter((t): t is string => typeof t === "string") : [];
}

export function isPrimaryConnection(conn: Connection): boolean {
  return Boolean(conn.config_json?.is_primary);
}

export const PRIMARY_ROLE_COLOR = "#D99B26";

export const ACTIVITY_TAG_COLORS: Record<string, string> = {
  College: "#2A8C9E",
  YouTube: "#D45263",
  Stickman: "#5B74C4",
  "Affiliate Marketing": "#9B5E86",
  Career: "#328E61",
  "Personal Projects": "#C17240",
  "Personal Finance": "#6E8B42",
};

export function connectionAccentColor(conn: Connection): string | null {
  if (isPrimaryConnection(conn)) return PRIMARY_ROLE_COLOR;
  const firstTag = connectionTags(conn)[0];
  return firstTag ? ACTIVITY_TAG_COLORS[firstTag] ?? "#6B7280" : null;
}

export function primaryIdentity(conn: Connection): string {
  const id = conn.account_identity?.trim();
  return id || conn.account_alias;
}
