import type {
  ActivityLog,
  ApprovalRequest,
  Connection,
  CustomMcpPreview,
  DesktopPreferences,
  DesktopStatus,
  McpSetupInfo,
  Overview,
  Provider,
  SettingsInfo,
  ToolItem,
  UsageSummary,
  WorkflowsResponse,
  Workspace,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const TOKEN_KEY = "relayvault-auth-token";

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export function getAuthToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearAuthToken(): void {
  window.localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
  const text = await res.text();
  const data = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  if (!res.ok) {
    throw new ApiError(
      res.status,
      typeof data.error === "string" ? data.error : "request_failed",
      typeof data.message === "string" ? data.message : `Request failed (${res.status})`,
      typeof data.details === "object" && data.details !== null
        ? (data.details as Record<string, unknown>)
        : {}
    );
  }
  return data as unknown as T;
}

export const api = {
  health: () =>
    request<{ status: string; deploy_mode?: string; auth_required?: boolean; vault_backend?: string }>("/api/health"),
  register: (body: { email: string; password: string; display_name?: string }) =>
    request<{ access_token: string; token_type: string; user: AuthUser }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  login: (body: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string; user: AuthUser }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  me: () => request<AuthUser>("/api/auth/me"),
  overview: () => request<Overview>("/api/overview"),
  providers: () => request<Provider[]>("/api/providers"),
  workspaces: () => request<Workspace[]>("/api/workspaces"),
  createWorkspace: (body: {
    name: string;
    description: string;
    color: string;
    default_write_policy: "read_only" | "approval_required";
  }) => request<Workspace>("/api/workspaces", { method: "POST", body: JSON.stringify(body) }),
  updateWorkspace: (id: string, body: Partial<Workspace>) =>
    request<Workspace>(`/api/workspaces/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteWorkspace: (id: string) =>
    request<{ deleted: boolean }>(`/api/workspaces/${id}`, { method: "DELETE" }),

  connections: (params?: { workspace_id?: string; provider_id?: string; integration_type?: string }) => {
    const qs = new URLSearchParams();
    if (params?.workspace_id) qs.set("workspace_id", params.workspace_id);
    if (params?.provider_id) qs.set("provider_id", params.provider_id);
    if (params?.integration_type) qs.set("integration_type", params.integration_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<Connection[]>(`/api/connections${suffix}`);
  },
  createConnection: (body: Record<string, unknown>) =>
    request<Connection>("/api/connections", { method: "POST", body: JSON.stringify(body) }),
  updateConnection: (id: string, body: Record<string, unknown>) =>
    request<Connection>(`/api/connections/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  setCredential: (id: string, body: { token_or_key: string; label?: string }) =>
    request<Connection>(`/api/connections/${id}/credential`, { method: "POST", body: JSON.stringify(body) }),
  removeConnection: (id: string) =>
    request<{ deleted: boolean }>(`/api/connections/${id}`, { method: "DELETE" }),
  testConnection: (id: string) =>
    request<{ healthy: boolean; status: string; message: string }>(`/api/connections/${id}/test`, {
      method: "POST",
    }),
  reconnectConnection: (id: string) =>
    request<Connection>(`/api/connections/${id}/reconnect`, { method: "POST" }),
  discoverTools: (id: string) =>
    request<Connection>(`/api/connections/${id}/discover-tools`, { method: "POST" }),
  approveCommand: (id: string) =>
    request<Connection>(`/api/connections/${id}/approve-command`, { method: "POST" }),
  healthCheckAll: () =>
    request<Array<{ connection_id: string; healthy: boolean; status: string; message: string }>>(
      "/api/connections/health-check-all",
      { method: "POST" }
    ),

  importCustomMcp: (body: {
    json_config: string;
    workspace_id: string;
    permission_mode: "read_only" | "approval_required";
    user_approved_command: boolean;
    dry_run: boolean;
  }) =>
    request<{
      dry_run: boolean;
      servers: CustomMcpPreview[];
      imported: Connection[];
      errors?: Array<{ name: string; error: string }>;
    }>("/api/mcp/import", { method: "POST", body: JSON.stringify(body) }),
  mcpSetup: () => request<McpSetupInfo>("/api/mcp/setup"),
  mcpPresets: () => request<Record<string, string>>("/api/mcp/presets"),
  quickConnectMcp: (body: {
    input: string;
    name?: string;
    token?: string;
    user_approved_command?: boolean;
  }) =>
    request<{
      mode: "url" | "json";
      connection?: Connection;
      imported?: Connection[];
      errors?: Array<{ name: string; error: string }>;
    }>("/api/mcp/quick-connect", { method: "POST", body: JSON.stringify(body) }),
  installAiClient: (clientId: string, body: { mode?: "stdio" | "http"; confirm: boolean }) =>
    request<{
      installed: boolean;
      already_configured: boolean;
      client_id: string;
      path: string;
      backup_path: string | null;
    }>(`/api/mcp/install/${encodeURIComponent(clientId)}`, { method: "POST", body: JSON.stringify(body) }),
  workflows: () => request<WorkflowsResponse>("/api/workflows"),
  startGoogleOAuth: (connectionId: string) =>
    request<{ authorization_url: string; state: string }>(
      `/api/oauth/google/start?connection_id=${encodeURIComponent(connectionId)}`
    ),

  tools: (params?: { workspace_id?: string; connection_id?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.workspace_id) qs.set("workspace_id", params.workspace_id);
    if (params?.connection_id) qs.set("connection_id", params.connection_id);
    if (params?.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<ToolItem[]>(`/api/tools${suffix}`);
  },
  toggleTool: (id: string) =>
    request<{ id: string; enabled: boolean }>(`/api/tools/${id}/toggle`, { method: "PATCH" }),
  invokeTool: (body: {
    connection_id?: string;
    tool_name: string;
    arguments: Record<string, unknown>;
    approval_id?: string;
  }) => request<Record<string, unknown>>("/api/tools/invoke", { method: "POST", body: JSON.stringify(body) }),

  approvals: (status?: string) =>
    request<ApprovalRequest[]>(status ? `/api/approvals?status=${encodeURIComponent(status)}` : "/api/approvals"),
  decideApproval: (id: string, decision: "approved" | "denied", note = "") =>
    request<ApprovalRequest>(`/api/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    }),

  logs: (params?: { status?: string; connection_id?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.connection_id) qs.set("connection_id", params.connection_id);
    if (params?.limit) qs.set("limit", String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<ActivityLog[]>(`/api/logs${suffix}`);
  },
  usage: () => request<UsageSummary>("/api/usage"),
  settings: () => request<SettingsInfo>("/api/settings"),
  desktopPreferences: () => request<DesktopPreferences>("/api/desktop/preferences"),
  updateDesktopPreferences: (body: Partial<DesktopPreferences>) =>
    request<DesktopPreferences>("/api/desktop/preferences", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  desktopStatus: () => request<DesktopStatus>("/api/desktop/status"),
  exportConfig: () => request<Record<string, unknown>>("/api/export/config"),
};
