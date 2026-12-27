import { useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  KeyRound,
  Plus,
  RefreshCw,
  Server,
  Sparkles,
  Terminal,
  Zap,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { AiClientConfig, Connection, McpSetupInfo } from "../types";
import { primaryIdentity } from "../types";
import { Badge, Button, Card, Input } from "../components/ui/primitives";
import { StatusBadge } from "../components/common/StatusBadge";

const QUICK_PRESETS = [
  { id: "github_mcp", label: "GitHub MCP", url: "https://api.githubcopilot.com/mcp/readonly" },
  { id: "vercel_mcp", label: "Vercel MCP", url: "https://mcp.vercel.com" },
  { id: "cloudflare_mcp", label: "Cloudflare MCP", url: "https://mcp.cloudflare.com/mcp" },
  { id: "zapier_mcp", label: "Zapier MCP", url: "" },
];

export function McpServersPage({
  setup,
  connections,
  onAddConnection,
  onChanged,
}: {
  setup: McpSetupInfo | null;
  connections: Connection[];
  onAddConnection: () => void;
  onChanged: () => void;
}) {
  // Quick Connect (downstream MCPs)
  const [quickInput, setQuickInput] = useState("");
  const [quickName, setQuickName] = useState("");
  const [quickToken, setQuickToken] = useState("");
  const [approveLocalCmd, setApproveLocalCmd] = useState(false);
  const [quickBusy, setQuickBusy] = useState(false);
  const [quickStatus, setQuickStatus] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  // 1-Click Connect AI Clients (upstream)
  const [installingId, setInstallingId] = useState<string | null>(null);
  const [installMsg, setInstallMsg] = useState<{ tone: "ok" | "err"; text: string } | null>(null);
  const [showManual, setShowManual] = useState(false);
  const [selectedClientId, setSelectedClientId] = useState("antigravity");
  const [mode, setMode] = useState<"stdio" | "http">("stdio");
  const [copied, setCopied] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const externalServers = connections.filter((c) => c.integration_type === "external_mcp");
  const looksLikeJson = quickInput.trim().startsWith("{");
  const looksLikeStdio = looksLikeJson && quickInput.includes('"command"');

  const clients: AiClientConfig[] = setup?.clients ?? (
    setup
      ? [
          {
            id: "antigravity",
            name: "Google Antigravity",
            config_path: setup.antigravity_config_path_global,
            format: "json",
            preferred_transport: "stdio",
            installed: false,
            status: "not_configured",
            status_label: "Not added yet",
            stdio_config: setup.stdio_config,
            http_config: setup.streamable_http_config,
            steps: ["Click Auto-Connect below."],
          },
        ]
      : []
  );

  const activeClient = clients.find((c) => c.id === selectedClientId) ?? clients[0] ?? null;
  const effectiveMode = mode === "http" && activeClient && activeClient.http_config === null ? "stdio" : mode;
  const rawPayload = activeClient
    ? effectiveMode === "stdio"
      ? activeClient.stdio_config
      : activeClient.http_config
    : null;
  const configText =
    rawPayload === null
      ? ""
      : typeof rawPayload === "string"
        ? rawPayload
        : JSON.stringify(rawPayload, null, 2);

  async function handleQuickConnect(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = quickInput.trim();
    if (!cleaned) {
      setQuickStatus({ tone: "err", text: "Paste an MCP URL (https://...) or JSON snippet first." });
      return;
    }
    setQuickBusy(true);
    setQuickStatus(null);
    try {
      const res = await api.quickConnectMcp({
        input: cleaned,
        name: quickName.trim() || undefined,
        token: quickToken.trim() || undefined,
        user_approved_command: approveLocalCmd,
      });
      if (res.mode === "url" && res.connection) {
        const c = res.connection;
        setQuickStatus({
          tone: c.status === "healthy" ? "ok" : "err",
          text:
            c.status === "healthy"
              ? `Connected ${c.display_name}! Discovered ${c.tool_count} tool(s).`
              : `Saved ${c.display_name}, needs auth or check: ${c.last_health_message}`,
        });
      } else {
        const count = res.imported?.length ?? 0;
        if (count > 0) {
          setQuickStatus({ tone: "ok", text: `Imported ${count} MCP server(s)!` });
        } else {
          const errs = res.errors?.map((er) => `${er.name}: ${er.error}`).join(" | ") || "Nothing imported.";
          setQuickStatus({ tone: "err", text: errs });
        }
      }
      setQuickInput("");
      setQuickName("");
      setQuickToken("");
      setApproveLocalCmd(false);
      onChanged();
    } catch (err) {
      setQuickStatus({
        tone: "err",
        text: err instanceof ApiError ? err.message : "Failed to connect MCP server.",
      });
    } finally {
      setQuickBusy(false);
    }
  }

  async function handleAutoInstall(cl: AiClientConfig) {
    const target = cl.resolved_path || cl.config_path;
    const ok = window.confirm(
      `Add OmniMCP to ${cl.name}?\n\nFile: ${target}\n\nExisting servers will be preserved and a .omnimcp.bak backup will be saved.`
    );
    if (!ok) return;
    setInstallingId(cl.id);
    setInstallMsg(null);
    try {
      const res = await api.installAiClient(cl.id, { mode: "stdio", confirm: true });
      setInstallMsg({
        tone: "ok",
        text: res.already_configured
          ? `${cl.name} is already connected to OmniMCP.`
          : `Connected ${cl.name}! Restart or reload ${cl.name} to load OmniMCP tools.`,
      });
      onChanged();
    } catch (err) {
      setInstallMsg({
        tone: "err",
        text: err instanceof ApiError ? err.message : `Could not update ${cl.name} config.`,
      });
    } finally {
      setInstallingId(null);
    }
  }

  async function copyConfig() {
    await navigator.clipboard.writeText(configText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-[var(--border)] pb-4">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em]">MCP Servers</h1>
          <p className="mt-1 text-[13px] text-[var(--text-muted)]">
            Paste any MCP URL or JSON to add it, or click Auto-Connect to link your AI app in one step.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={onAddConnection}>
          <Plus className="h-3.5 w-3.5" /> Full wizard
        </Button>
      </div>

      {/* 1. SUPER SIMPLE QUICK CONNECT */}
      <Card className="rv-spotlight p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-[15px] font-semibold">
              <Zap className="h-4 w-4 text-[var(--accent-secondary)]" />
              Quick Connect MCP
            </h2>
            <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">
              Just paste a server URL (like Zapier, Vercel, Cloudflare, GitHub) or an <code className="font-mono">mcpServers</code> JSON block.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {QUICK_PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  if (p.url) {
                    setQuickInput(p.url);
                    setQuickName(p.label);
                  } else {
                    setQuickInput("");
                    setQuickName("Zapier MCP");
                  }
                  setQuickStatus(null);
                }}
                className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text)] cursor-pointer transition-colors"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={(e) => void handleQuickConnect(e)} className="space-y-3">
          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-12">
            <Input
              aria-label="Paste MCP URL or JSON"
              placeholder="Paste https://... MCP URL or { mcpServers: ... } JSON"
              value={quickInput}
              onChange={(e) => setQuickInput(e.target.value)}
              className="md:col-span-6 font-mono text-[12.5px]"
            />
            <Input
              aria-label="Optional server name"
              placeholder="Name (optional)"
              value={quickName}
              onChange={(e) => setQuickName(e.target.value)}
              className="md:col-span-3 text-[12.5px]"
            />
            <Button type="submit" variant="primary" disabled={quickBusy} className="md:col-span-3">
              <Sparkles className="h-3.5 w-3.5" />
              {quickBusy ? "Connecting…" : "Connect MCP"}
            </Button>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[12px]">
            <div className="relative flex-1 min-w-[220px]">
              <KeyRound className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
              <Input
                type="password"
                autoComplete="off"
                aria-label="Optional Bearer token"
                placeholder="Optional Bearer token (stored safely in Windows Credential Manager)"
                value={quickToken}
                onChange={(e) => setQuickToken(e.target.value)}
                className="pl-8 py-1.5 font-mono text-[12px]"
              />
            </div>
            {looksLikeStdio && (
              <label className="flex items-center gap-1.5 text-[var(--warning)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={approveLocalCmd}
                  onChange={(e) => setApproveLocalCmd(e.target.checked)}
                />
                <span>Trust &amp; run local command</span>
              </label>
            )}
          </div>
        </form>

        {quickStatus && (
          <div
            className={`rounded-[8px] border px-3 py-2 text-[12px] ${
              quickStatus.tone === "ok"
                ? "border-[var(--healthy)]/35 bg-[var(--healthy-bg)] text-[var(--healthy)]"
                : "border-[var(--warning-dot)]/45 bg-[var(--warning-bg)] text-[var(--warning)]"
            }`}
          >
            {quickStatus.text}
          </div>
        )}
      </Card>

      {/* 2. ONE-CLICK CONNECT TO AI */}
      {setup && (
        <Card className="p-5 space-y-4">
          <div>
            <h2 className="flex items-center gap-2 text-[15px] font-semibold">
              <Terminal className="h-4 w-4 text-[var(--accent-secondary)]" />
              Connect to AI (1-Click)
            </h2>
            <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">
              Connect OmniMCP once. Every new account or MCP you add shows up automatically. Backups are saved before editing.
            </p>
          </div>

          {installMsg && (
            <div
              className={`rounded-[8px] border px-3 py-2 text-[12px] ${
                installMsg.tone === "ok"
                  ? "border-[var(--healthy)]/35 bg-[var(--healthy-bg)] text-[var(--healthy)]"
                  : "border-[var(--danger-dot)]/45 bg-[var(--danger-bg)] text-[var(--danger)]"
              }`}
            >
              {installMsg.text}
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {clients.map((cl) => (
              <div
                key={cl.id}
                className="flex flex-col justify-between gap-3 rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)]/55 p-3.5"
              >
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold">{cl.name}</span>
                    <Badge tone={cl.installed ? "success" : "neutral"}>
                      {cl.installed ? "Connected" : "Not added"}
                    </Badge>
                  </div>
                  <div className="truncate font-mono text-[10.5px] text-[var(--text-muted)]" title={cl.config_path}>
                    {cl.config_path}
                  </div>
                </div>
                <Button
                  variant={cl.installed ? "secondary" : "primary"}
                  size="sm"
                  className="w-full"
                  disabled={installingId === cl.id}
                  onClick={() => void handleAutoInstall(cl)}
                >
                  {installingId === cl.id
                    ? "Connecting…"
                    : cl.installed
                      ? "Re-check / Update"
                      : "Auto-Connect"}
                </Button>
              </div>
            ))}
          </div>

          {/* Collapsible Manual Copy Section */}
          <div className="border-t border-[var(--border)] pt-3">
            <button
              type="button"
              onClick={() => setShowManual((v) => !v)}
              className="flex items-center gap-1.5 text-[12px] font-medium text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
            >
              {showManual ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
              Manual copy config (JSON / TOML)
            </button>

            {showManual && activeClient && (
              <div className="mt-3 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="AI clients">
                    {clients.map((cl) => (
                      <button
                        key={cl.id}
                        role="tab"
                        type="button"
                        aria-selected={cl.id === activeClient.id}
                        onClick={() => setSelectedClientId(cl.id)}
                        className={`rounded-[7px] border px-2.5 py-1 text-[11.5px] font-medium cursor-pointer ${
                          cl.id === activeClient.id
                            ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-ink)]"
                            : "border-[var(--border)] text-[var(--text-muted)]"
                        }`}
                      >
                        {cl.name}
                      </button>
                    ))}
                  </div>
                  <div className="flex rounded-[7px] border border-[var(--border)] bg-[var(--bg-secondary)] p-0.5 text-[11.5px]">
                    <button
                      type="button"
                      onClick={() => setMode("stdio")}
                      className={`rounded-[5px] px-2 py-0.5 cursor-pointer ${effectiveMode === "stdio" ? "bg-[var(--surface)] font-medium" : "text-[var(--text-muted)]"}`}
                    >
                      stdio
                    </button>
                    <button
                      type="button"
                      disabled={activeClient.http_config === null}
                      onClick={() => setMode("http")}
                      className={`rounded-[5px] px-2 py-0.5 ${
                        activeClient.http_config === null
                          ? "opacity-40 cursor-not-allowed"
                          : effectiveMode === "http"
                            ? "bg-[var(--surface)] font-medium cursor-pointer"
                            : "text-[var(--text-muted)] cursor-pointer"
                      }`}
                    >
                      HTTP
                    </button>
                  </div>
                </div>
                <div className="relative">
                  <pre className="overflow-x-auto rounded-[10px] border border-[var(--border)] bg-[var(--bg)] p-4 text-[12px] font-mono">
                    {configText}
                  </pre>
                  <Button variant="secondary" size="sm" className="absolute right-2.5 top-2.5" onClick={() => void copyConfig()}>
                    {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                    {copied ? "Copied" : "Copy"}
                  </Button>
                </div>
              </div>
            )}
          </div>
        </Card>
      )}

      {/* 3. CONNECTED EXTERNAL MCP SERVERS */}
      <div className="space-y-3">
        <h2 className="text-[15px] font-semibold">Connected external MCP servers ({externalServers.length})</h2>
        {message && (
          <div className="rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] px-3 py-2 text-[12px]">
            {message}
          </div>
        )}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {externalServers.map((srv) => (
            <Card key={srv.id} className="p-4 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <Server className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span className="truncate text-[13px] font-semibold">{srv.display_name}</span>
                      {srv.is_mock && <Badge tone="mock">Demo</Badge>}
                    </div>
                    <div className="truncate text-[11px] text-[var(--text-muted)]">
                      {primaryIdentity(srv)} · {srv.transport_type} · {srv.tool_count} tools
                    </div>
                  </div>
                </div>
                <StatusBadge status={srv.enabled ? srv.status : "disabled"} />
              </div>
              <div className="flex items-center justify-between pt-1 text-[11px] text-[var(--text-muted)]">
                <span>
                  {srv.user_approved_command || srv.transport_type === "streamable_http"
                    ? "Command approved"
                    : "Awaiting approval"}
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    void api
                      .discoverTools(srv.id)
                      .then((updated) => {
                        setMessage(`Rediscovered ${updated.tool_count} tool(s) from ${updated.display_name}.`);
                        onChanged();
                      })
                      .catch((e) => setMessage(e instanceof ApiError ? e.message : "Discovery failed."));
                  }}
                >
                  <RefreshCw className="h-3 w-3" /> Rediscover
                </Button>
              </div>
            </Card>
          ))}
          {externalServers.length === 0 && (
            <Card className="p-6 text-center text-[12.5px] text-[var(--text-muted)] md:col-span-2">
              No external MCP servers yet. Paste a URL or JSON in Quick Connect above to add one in seconds.
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
