import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import App from "../App";

const mockOverview = {
  total_connections: 1,
  connected_providers: 1,
  active_workspaces: 1,
  healthy_connections: 1,
  attention_connections: 0,
  disabled_connections: 0,
  available_tools: 3,
  pending_approvals: 0,
  total_recorded_calls: 0,
  mock_connections: 0,
  vault_backend: "keyring:WinVaultKeyring",
  recent_activity: [],
  usage_by_provider: [],
};

const mockWorkspaces = [
  {
    id: "ws_1",
    name: "Default",
    slug: "default",
    description: "Default internal grouping",
    color: "sage",
    default_write_policy: "approval_required",
    allowed_risk_levels: ["read", "write"],
    connection_count: 1,
    tool_count: 3,
    created_at: "2026-12-22T00:00:00",
    updated_at: "2026-12-22T00:00:00",
  },
];

const mockConnections = [
  {
    id: "conn_first",
    provider_id: "gmail",
    provider_name: "Gmail",
    workspace_id: "ws_1",
    workspace_name: "Default",
    display_name: "Main Gmail",
    account_alias: "main",
    account_identity: "student@example.com",
    integration_type: "native",
    transport_type: "native",
    credential_ref: "relayvault://conn/conn_first/secret",
    has_credential: true,
    auth_method: "oauth2_pkce",
    auth_state: "authorized",
    status: "healthy",
    enabled: true,
    is_mock: false,
    permission_mode: "read_only",
    granted_permissions: ["gmail.readonly"],
    config_json: { activity_tags: ["College", "Career"] },
    user_approved_command: false,
    last_health_message: "Healthy",
    tool_count: 3,
    created_at: "2026-12-22T00:00:00",
    updated_at: "2026-12-22T00:00:00",
    last_successful_at: "2026-12-22T00:00:00",
  },
];

const mockProviders = [
  {
    id: "gmail",
    name: "Gmail",
    category: "Email and communication",
    integration_type: "native",
    implementation_status: "working_native",
    auth_method: "oauth2_pkce",
    description: "Real Gmail OAuth integration.",
    capabilities: ["search_emails", "read_email"],
    rate_limit_note: "Free Gmail API quota",
    is_mock: false,
    supports_multi_account: true,
    docs_url: "",
    connection_count: 1,
  },
  {
    id: "vercel_mcp",
    name: "Vercel Official MCP",
    category: "Website deployment",
    integration_type: "external_mcp",
    implementation_status: "working_mcp",
    auth_method: "oauth2_remote",
    description: "Official remote Vercel MCP.",
    capabilities: ["deployments"],
    rate_limit_note: "Hobby limits apply",
    is_mock: false,
    supports_multi_account: true,
    docs_url: "",
    connection_count: 0,
  },
];

describe("OmniMCP Desktop Dashboard", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        if (url.includes("/api/connections/health-check-all") && init?.method === "POST") {
          return Promise.resolve(
            new Response(JSON.stringify([{ connection_id: "conn_first", healthy: true, status: "healthy", message: "OK" }]))
          );
        }
        if (url.includes("/api/connections/conn_first") && init?.method === "PATCH") {
          const body = JSON.parse(String(init.body || "{}")) as Record<string, unknown>;
          return Promise.resolve(new Response(JSON.stringify({ ...mockConnections[0], ...body })));
        }
        if (url.includes("/credential") && init?.method === "POST") {
          return Promise.resolve(
            new Response(JSON.stringify({ ...mockConnections[0], config_json: { credential_hint: "OS vault · ••••5678" } }))
          );
        }
        if (url.includes("/api/overview")) return Promise.resolve(new Response(JSON.stringify(mockOverview)));
        if (url.includes("/api/connections")) return Promise.resolve(new Response(JSON.stringify(mockConnections)));
        if (url.includes("/api/providers")) return Promise.resolve(new Response(JSON.stringify(mockProviders)));
        if (url.includes("/api/workspaces")) return Promise.resolve(new Response(JSON.stringify(mockWorkspaces)));
        if (url.includes("/api/tools")) return Promise.resolve(new Response(JSON.stringify([])));
        if (url.includes("/api/approvals")) return Promise.resolve(new Response(JSON.stringify([])));
        if (url.includes("/api/logs")) return Promise.resolve(new Response(JSON.stringify([])));
        if (url.includes("/api/workflows")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                activity_tags: ["Stickman", "YouTube", "Affiliate Marketing", "Career", "College"],
                workflows: [
                  {
                    id: "stickman",
                    tag: "Stickman",
                    title: "Stickman Content Workflow",
                    summary: "No public Stickman API exists.",
                    providers: ["google_docs", "youtube"],
                    steps: ["Store scripts"],
                    manual_handoffs: ["Render locally"],
                    safety_note: "Never replaces email identity.",
                    connected_providers: [],
                    missing_providers: ["google_docs", "youtube"],
                    tagged_connections: [],
                    ready_ratio: "0/2",
                  },
                ],
              })
            )
          );
        }
        if (url.includes("/api/desktop/preferences")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                launcher_enabled: true,
                launcher_always_on_top: true,
                launcher_x: null,
                launcher_y: null,
                launcher_snap_edge: "right",
                window_width: 1280,
                window_height: 840,
                window_maximized: false,
                launch_on_startup: false,
                start_minimized: false,
                close_to_background: true,
                reduced_motion: "system",
                map_node_positions: {},
              })
            )
          );
        }
        if (url.includes("/api/desktop/status")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                service: "RelayVault",
                pid: 100,
                host: "127.0.0.1",
                port: 8000,
                url: "http://127.0.0.1:8000",
                mcp_http_url: "http://127.0.0.1:8000/mcp",
                uptime_seconds: 10,
                pid_file: "relayvault.pid",
                runtimes: {
                  edge_app_window: true,
                  chrome_app_window: true,
                  cargo_installed: false,
                  rustc_installed: false,
                  pyinstaller_installed: false,
                  tauri_build_ready: false,
                  tkinter_available: true,
                },
              })
            )
          );
        }
        if (url.includes("/api/usage")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                total_calls: 0,
                ok_calls: 0,
                error_calls: 0,
                blocked_calls: 0,
                avg_duration_ms: 0,
                by_connection: [],
                by_provider: [],
                by_workspace: [],
                recent_calls: [],
              })
            )
          );
        }
        if (url.includes("/api/mcp/setup")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                server_name: "OmniMCP",
                tool_mode: "both",
                http_endpoint: "http://127.0.0.1:8000/mcp",
                stdio_entrypoint: "python -m app.mcp_stdio",
                backend_dir: "backend",
                antigravity_config_path_global: "~/.gemini/config/mcp_config.json",
                antigravity_config_path_workspace: ".agents/mcp_config.json",
                stdio_config: { mcpServers: { omnimcp: { command: "python", args: ["-m", "app.mcp_stdio"] } } },
                streamable_http_config: { mcpServers: { omnimcp: { serverUrl: "http://127.0.0.1:8000/mcp" } } },
                clients: [
                  {
                    id: "antigravity",
                    name: "Google Antigravity",
                    config_path: "~/.gemini/config/mcp_config.json",
                    format: "json",
                    preferred_transport: "stdio",
                    status: "user_managed",
                    status_label: "Not auto-modified",
                    stdio_config: { mcpServers: { omnimcp: { command: "python" } } },
                    http_config: { mcpServers: { omnimcp: { serverUrl: "http://127.0.0.1:8000/mcp" } } },
                    steps: ["Merge entry."],
                  },
                  {
                    id: "codex",
                    name: "OpenAI Codex",
                    config_path: "~/.codex/config.toml",
                    format: "toml",
                    preferred_transport: "stdio",
                    status: "user_managed",
                    status_label: "Config ready",
                    stdio_config: '[mcp_servers.omnimcp]\ncommand = "python"',
                    http_config: '[mcp_servers.omnimcp]\nurl = "http://127.0.0.1:8000/mcp"',
                    steps: ["Append block."],
                  },
                ],
                auth_token_required: false,
                notes: ["Configure once."],
              })
            )
          );
        }
        if (url.includes("/api/settings")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                env: "development",
                host: "127.0.0.1",
                port: 8000,
                mcp_tool_mode: "both",
                rate_limit_per_minute: 60,
                approval_ttl_minutes: 15,
                seed_demo_data: false,
                auth_token_configured: false,
                vault_probe: { ok: true, backend: "keyring:WinVaultKeyring" },
                oauth_readiness: {
                  google_oauth_enabled: false,
                  reason: "Missing client id",
                  pkce_supported: true,
                  refresh_supported: true,
                  default_gmail_scope: "gmail.readonly",
                },
                db_location: "data/relayvault.db",
              })
            )
          );
        }
        return Promise.resolve(new Response("{}"));
      })
    );
  });

  it("renders 8-page OmniMCP nav WITHOUT Workspaces tab", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: /^Workspaces$/i })).not.toBeInTheDocument();
    expect(screen.getByText("OmniMCP")).toBeInTheDocument();
    expect(screen.getByText("Connection Health")).toBeInTheDocument();
  });

  it("supports 4-column Connection Map, Workflow Packs, List View, and Grid", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /^Connections/i }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Connections" })).toBeInTheDocument());

    expect(screen.getByText("Account → Apps & MCP → OmniMCP → AI Clients")).toBeInTheDocument();
    expect(screen.getAllByText("student@example.com").length).toBeGreaterThanOrEqual(1);
    fireEvent.click(screen.getByRole("button", { name: /Workflow Packs/i }));
    expect(screen.getByText("Stickman Content Workflow")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /List View/i }));
    expect(screen.getByRole("tab", { name: /student@example.com/i })).toBeInTheDocument();
    expect(screen.getByLabelText("Credential for Main Gmail")).toHaveAttribute("type", "password");

    fireEvent.click(screen.getByRole("button", { name: /^Grid$/i }));
    fireEvent.click(screen.getByRole("button", { name: /Manage Main Gmail/i }));
    expect(screen.getByRole("dialog", { name: "Main Gmail" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Close$/i }));
  });

  it("opens 6-step Add Connection wizard, Connect to AI tabs, theme switcher, and Minimized Launcher", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /^Light theme$/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: /^MCP Servers$/i }));
    await waitFor(() => expect(screen.getByText("Quick Connect MCP")).toBeInTheDocument());
    expect(screen.getByText("Connect to AI (1-Click)")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Manual copy config/i }));
    fireEvent.click(screen.getByRole("tab", { name: /OpenAI Codex/i }));
    expect(screen.getByText(/\[mcp_servers\.omnimcp\]/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Overview$/i }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument());
    fireEvent.click(screen.getAllByRole("button", { name: /Add Connection/i })[0]!);
    expect(screen.getByRole("dialog", { name: "Add Connection" })).toBeInTheDocument();
    expect(screen.getByText("1. Integration")).toBeInTheDocument();
    expect(screen.getByText("2. Account")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });

    fireEvent.click(screen.getByRole("button", { name: /Minimize to launcher/i }));
    await waitFor(() => expect(screen.getByText("OmniMCP is running in the background")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Expand App/i }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument());
  });
});
