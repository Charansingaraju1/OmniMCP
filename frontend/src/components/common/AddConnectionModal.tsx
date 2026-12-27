import React, { useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, KeyRound, Search } from "lucide-react";
import { api, ApiError } from "../../lib/api";
import type { Connection, CustomMcpPreview, Provider, Workspace } from "../../types";
import { primaryIdentity } from "../../types";
import { cn } from "../../lib/utils";
import { ProviderIcon } from "./ProviderIcon";
import { ImplementationBadge } from "./StatusBadge";
import { Badge, Button, Dialog, Input, Textarea } from "../ui/primitives";

const DEFAULT_ACTIVITY_TAGS = [
  "Stickman",
  "YouTube",
  "Affiliate Marketing",
  "Career",
  "College",
  "Personal Projects",
  "Personal Finance",
];

const OFFICIAL_MCP_URLS: Record<string, string> = {
  github_mcp: "https://api.githubcopilot.com/mcp/readonly",
  vercel_mcp: "https://mcp.vercel.com",
  cloudflare_mcp: "https://mcp.cloudflare.com/mcp",
};

const SAMPLE_MCP_JSON = JSON.stringify(
  {
    mcpServers: {
      github_readonly: {
        serverUrl: "https://api.githubcopilot.com/mcp/readonly",
      },
    },
  },
  null,
  2
);

const STEP_LABELS = ["1. Integration", "2. Account", "3. Method", "4. Authorize", "5. Confirm", "6. Done"] as const;
type Step = 1 | 2 | 3 | 4 | 5 | 6;
type Method = "oauth" | "json" | "stdio" | "http";

export function AddConnectionModal({
  open,
  onClose,
  providers,
  workspaces,
  connections,
  initialAccountIdentity,
  initialProviderId,
  onCreated,
  onGoToTools,
}: {
  open: boolean;
  onClose: () => void;
  providers: Provider[];
  workspaces: Workspace[];
  connections: Connection[];
  initialAccountIdentity?: string | null;
  initialProviderId?: string | null;
  onCreated: () => void;
  onGoToTools?: () => void;
}) {
  const [step, setStep] = useState<Step>(1);
  const [dirSearch, setDirSearch] = useState("");
  const [dirCategory, setDirCategory] = useState("");
  const [selectedProvider, setSelectedProvider] = useState<Provider | null>(null);

  const [accountChoice, setAccountChoice] = useState<"existing" | "new">("new");
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [selectedTags, setSelectedTags] = useState<string[]>([]);

  const [method, setMethod] = useState<Method>("oauth");
  const [jsonConfig, setJsonConfig] = useState(SAMPLE_MCP_JSON);
  const [previews, setPreviews] = useState<CustomMcpPreview[] | null>(null);
  const [serverUrl, setServerUrl] = useState("https://mcp.vercel.com");
  const [command, setCommand] = useState("");
  const [argsText, setArgsText] = useState("");

  const [tokenSecret, setTokenSecret] = useState("");
  const [permissionMode, setPermissionMode] = useState<"read_only" | "approval_required">("read_only");
  const [userApprovedCmd, setUserApprovedCmd] = useState(false);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdId, setCreatedId] = useState<string | null>(null);
  const [createdLabel, setCreatedLabel] = useState("");
  const [createdTools, setCreatedTools] = useState(0);

  const existingIdentities = useMemo(() => {
    const map = new Map<string, number>();
    connections.forEach((c) => {
      const id = primaryIdentity(c);
      map.set(id, (map.get(id) ?? 0) + 1);
    });
    return Array.from(map.entries()).map(([identity, count]) => ({ identity, count }));
  }, [connections]);

  const categories = useMemo(
    () => Array.from(new Set(providers.map((p) => p.category))).sort(),
    [providers]
  );

  const filteredProviders = useMemo(() => {
    const q = dirSearch.trim().toLowerCase();
    return providers.filter((p) => {
      if (dirCategory && p.category !== dirCategory) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.category.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        p.capabilities.some((cap) => cap.toLowerCase().includes(q))
      );
    });
  }, [providers, dirSearch, dirCategory]);

  React.useEffect(() => {
    if (!open) return;
    const presetProv = initialProviderId
      ? providers.find((p) => p.id === initialProviderId && p.implementation_status !== "planned") ?? null
      : null;
    const first = presetProv ?? providers.find((p) => p.implementation_status !== "planned") ?? null;
    setStep(presetProv ? 2 : 1);
    setDirSearch("");
    setDirCategory("");
    setSelectedProvider(first);
    setAccountChoice(initialAccountIdentity ? "existing" : "new");
    setEmail(initialAccountIdentity ?? "");
    setDisplayName(first?.name ?? "");
    setSelectedTags([]);
    const presetUrl = first ? OFFICIAL_MCP_URLS[first.id] : undefined;
    if (presetUrl) {
      setMethod("http");
      setServerUrl(presetUrl);
    } else {
      setMethod(first?.integration_type === "external_mcp" ? "json" : "oauth");
    }
    setPreviews(null);
    setTokenSecret("");
    setPermissionMode("read_only");
    setUserApprovedCmd(false);
    setError(null);
    setCreatedId(null);
  }, [open, providers, initialAccountIdentity, initialProviderId]);

  function toggleTag(tag: string) {
    setSelectedTags((prev) => (prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]));
  }

  function makeSafeAlias(baseText: string): string {
    const provId = selectedProvider?.id ?? "custom_mcp";
    const base = baseText.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "account";
    const exists = connections.some((c) => c.provider_id === provId && c.account_alias === base);
    return exists ? `${base}_${Math.random().toString(36).slice(2, 5)}` : base;
  }

  async function validateJson() {
    setBusy(true);
    setError(null);
    try {
      const res = await api.importCustomMcp({
        json_config: jsonConfig,
        workspace_id: workspaces[0]?.id || "default",
        permission_mode: permissionMode,
        user_approved_command: userApprovedCmd,
        dry_run: true,
      });
      setPreviews(res.servers);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invalid MCP JSON.");
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    const wsId = workspaces[0]?.id || "";
    if (!wsId) {
      setError("No internal grouping record found in database. Refresh and retry.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (method === "json") {
        const res = await api.importCustomMcp({
          json_config: jsonConfig,
          workspace_id: wsId,
          permission_mode: permissionMode,
          user_approved_command: userApprovedCmd,
          dry_run: false,
        });
        if (res.errors?.length && res.imported.length === 0) {
          setError(res.errors.map((e) => `${e.name}: ${e.error}`).join(" | "));
          return;
        }
        setCreatedLabel(`${res.imported.length} MCP server(s)`);
        setCreatedTools(res.imported.reduce((sum, c) => sum + c.tool_count, 0));
      } else if (selectedProvider) {
        const label = displayName.trim() || selectedProvider.name;
        const alias = makeSafeAlias(email.split("@")[0] || displayName.trim() || selectedProvider.id);
        const created = await api.createConnection({
          provider_id: selectedProvider.id,
          workspace_id: wsId,
          display_name: label,
          account_alias: alias,
          account_identity: email.trim(),
          activity_tags: selectedTags,
          transport_type:
            selectedProvider.integration_type === "external_mcp"
              ? method === "stdio"
                ? "stdio"
                : "streamable_http"
              : "native",
          server_url: method === "http" ? serverUrl.trim() : undefined,
          command: method === "stdio" ? command.trim() : undefined,
          args: method === "stdio" ? argsText.split(/\s+/).filter(Boolean) : [],
          permission_mode: permissionMode,
          granted_permissions:
            permissionMode === "read_only" ? ["read"] : ["read", "write (approval required)"],
          user_approved_command: method === "stdio" ? userApprovedCmd : false,
        });
        if (tokenSecret.trim().length >= 4) {
          await api.setCredential(created.id, { token_or_key: tokenSecret.trim() });
          await api.testConnection(created.id).catch(() => null);
        }
        setCreatedId(created.id);
        setCreatedLabel(created.display_name);
        setCreatedTools(created.tool_count);
      }
      onCreated();
      setStep(6);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save connection.");
    } finally {
      setBusy(false);
    }
  }

  const isGoogleOAuth = selectedProvider?.auth_method === "oauth2_pkce" && selectedProvider.id !== "outlook" && selectedProvider.id !== "onedrive";

  async function launchGoogleOAuth() {
    if (!createdId) return;
    setError(null);
    try {
      const res = await api.startGoogleOAuth(createdId);
      window.open(res.authorization_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Google OAuth is not configured in .env yet.");
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      size="lg"
      title="Add Connection"
      description={`Step ${step} of 6 — Connect an app account or import an official/custom MCP server`}
    >
      <div className="space-y-5">
        <nav aria-label="Wizard steps" className="grid grid-cols-3 gap-1.5 sm:grid-cols-6">
          {STEP_LABELS.map((label, idx) => {
            const s = (idx + 1) as Step;
            const active = s === step;
            return (
              <button
                key={label}
                type="button"
                onClick={() => s < 6 && setStep(s)}
                className={cn(
                  "rounded-[6px] border px-2 py-1.5 text-left text-[11px] font-medium cursor-pointer truncate",
                  active
                    ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-ink)]"
                    : "border-[var(--border)] bg-[var(--bg-secondary)] text-[var(--text-muted)]"
                )}
              >
                {label}
              </button>
            );
          })}
        </nav>

        {error && (
          <div className="flex items-start gap-2 rounded-[8px] border border-[var(--danger-dot)] bg-[var(--danger-bg)] p-3 text-[12px] text-[var(--danger)]">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Step 1: 12-Category Searchable Integration Directory */}
        {step === 1 && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
                <Input
                  placeholder="Search Gmail, GitHub, Vercel, Cloudflare, YouTube, Zapier..."
                  value={dirSearch}
                  onChange={(e) => setDirSearch(e.target.value)}
                  className="pl-9 py-1.5 text-[12.5px]"
                />
              </div>
              <select
                aria-label="Filter category"
                value={dirCategory}
                onChange={(e) => setDirCategory(e.target.value)}
                className="rounded-[8px] border border-[var(--border)] bg-[var(--bg)] px-2.5 py-1.5 text-[12px]"
              >
                <option value="">All {categories.length} categories</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid max-h-[320px] grid-cols-1 gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
              {filteredProviders.map((prov) => {
                const planned = prov.implementation_status === "planned";
                const chosen = selectedProvider?.id === prov.id;
                return (
                  <button
                    key={prov.id}
                    type="button"
                    disabled={planned}
                    onClick={() => {
                      setSelectedProvider(prov);
                      const preset = OFFICIAL_MCP_URLS[prov.id];
                      if (preset) {
                        setMethod("http");
                        setServerUrl(preset);
                      } else {
                        setMethod(prov.integration_type === "external_mcp" ? "json" : "oauth");
                      }
                      setDisplayName(prov.name);
                    }}
                    className={cn(
                      "flex flex-col items-start gap-1.5 rounded-[10px] border p-3 text-left transition-colors",
                      planned && "opacity-55 cursor-not-allowed border-[var(--border)]",
                      !planned && chosen
                        ? "border-2 border-[var(--accent)] bg-[var(--accent-soft)] cursor-pointer"
                        : !planned && "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--accent)] cursor-pointer"
                    )}
                  >
                    <div className="flex w-full items-center justify-between gap-2">
                      <ProviderIcon providerId={prov.id} className="h-4 w-4 text-[var(--accent-secondary)]" />
                      <ImplementationBadge status={prov.implementation_status} isMock={prov.is_mock} />
                    </div>
                    <span className="text-[13px] font-semibold leading-4">{prov.name}</span>
                    <span className="text-[10.5px] font-medium text-[var(--text-muted)]">{prov.category}</span>
                    <span className="line-clamp-2 text-[11px] text-[var(--text-muted)]">{prov.description}</span>
                    {prov.rate_limit_note && (
                      <span className="line-clamp-1 text-[10px] text-[var(--text-muted)] opacity-80">
                        {prov.rate_limit_note}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Step 2: Existing account vs New account (NO workspace required) */}
        {step === 2 && (
          <div className="space-y-4">
            <div>
              <h3 className="text-[16px] font-semibold">Where would you like to add {selectedProvider?.name}?</h3>
              <p className="text-[12.5px] text-[var(--text-muted)]">
                Each integration keeps its own independent authentication and credential. Matching emails are never auto-merged.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <button
                type="button"
                disabled={existingIdentities.length === 0}
                onClick={() => {
                  setAccountChoice("existing");
                  if (!email && existingIdentities[0]) setEmail(existingIdentities[0].identity);
                }}
                className={cn(
                  "rounded-[10px] border p-3.5 text-left transition-colors",
                  existingIdentities.length === 0 && "opacity-45 cursor-not-allowed",
                  accountChoice === "existing"
                    ? "border-2 border-[var(--accent)] bg-[var(--accent-soft)]/60 cursor-pointer"
                    : "border-[var(--border)] cursor-pointer"
                )}
              >
                <div className="text-[13px] font-semibold">Add to an existing account</div>
                <div className="mt-0.5 text-[11.5px] text-[var(--text-muted)]">
                  Attach under an existing email identity ({existingIdentities.length} saved).
                </div>
              </button>
              <button
                type="button"
                onClick={() => setAccountChoice("new")}
                className={cn(
                  "rounded-[10px] border p-3.5 text-left transition-colors cursor-pointer",
                  accountChoice === "new"
                    ? "border-2 border-[var(--accent)] bg-[var(--accent-soft)]/60"
                    : "border-[var(--border)]"
                )}
              >
                <div className="text-[13px] font-semibold">Connect a new account</div>
                <div className="mt-0.5 text-[11.5px] text-[var(--text-muted)]">
                  Use the actual email address or verified provider username.
                </div>
              </button>
            </div>

            {accountChoice === "existing" && existingIdentities.length > 0 && (
              <div className="space-y-1.5">
                <label className="text-[12px] font-medium">Choose account email / identity</label>
                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                  {existingIdentities.map((acc) => (
                    <button
                      key={acc.identity}
                      type="button"
                      onClick={() => setEmail(acc.identity)}
                      className={cn(
                        "flex items-center justify-between rounded-[8px] border px-3 py-2 text-left text-[12px] cursor-pointer",
                        email === acc.identity ? "border-[var(--accent)] bg-[var(--accent-soft)]/40" : "border-[var(--border)]"
                      )}
                    >
                      <span className="truncate font-mono">{acc.identity}</span>
                      <span className="text-[10.5px] text-[var(--text-muted)]">{acc.count} apps</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label className="text-[12px] font-medium">Original email or verified username</label>
                <Input placeholder="name@gmail.com or @username" value={email} onChange={(e) => setEmail(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-[12px] font-medium">Secondary label (optional)</label>
                <Input placeholder={`e.g., ${selectedProvider?.name ?? "Connection"}`} value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-[12px] font-medium">Optional activity tags (for filtering only — never replaces email)</label>
              <div className="flex flex-wrap gap-1.5">
                {DEFAULT_ACTIVITY_TAGS.map((tag) => {
                  const active = selectedTags.includes(tag);
                  return (
                    <button
                      key={tag}
                      type="button"
                      onClick={() => toggleTag(tag)}
                      className={cn(
                        "rounded-full border px-2.5 py-1 text-[11px] font-medium cursor-pointer transition-colors",
                        active
                          ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-ink)]"
                          : "border-[var(--border)] text-[var(--text-muted)] hover:text-[var(--text)]"
                      )}
                    >
                      {tag}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* Step 3: Connection Method */}
        {step === 3 && (
          <div className="space-y-3">
            <div>
              <h3 className="text-[16px] font-semibold">Choose connection method</h3>
              <p className="text-[12.5px] text-[var(--text-muted)]">
                Official MCP servers and OAuth are preferred over manual API tokens where supported.
              </p>
            </div>
            <label
              className={cn(
                "flex items-start gap-3 rounded-[10px] border p-3.5 cursor-pointer",
                method === "oauth" ? "border-2 border-[var(--accent)] bg-[var(--bg-secondary)]" : "border-[var(--border)]"
              )}
            >
              <input type="radio" checked={method === "oauth"} onChange={() => setMethod("oauth")} className="mt-1" />
              <div>
                <div className="text-[13px] font-semibold">
                  {isGoogleOAuth ? "Sign in with Google (OAuth 2.0 PKCE + token)" : "Official API Token / OAuth Sign-In"}
                </div>
                <div className="text-[12px] text-[var(--text-muted)]">
                  Saved strictly inside Windows Credential Manager — never stored in plaintext SQLite.
                </div>
              </div>
            </label>

            {selectedProvider?.integration_type === "external_mcp" && (
              <>
                <label
                  className={cn(
                    "flex items-start gap-3 rounded-[10px] border p-3.5 cursor-pointer",
                    method === "http" ? "border-2 border-[var(--accent)] bg-[var(--bg-secondary)]" : "border-[var(--border)]"
                  )}
                >
                  <input type="radio" checked={method === "http"} onChange={() => setMethod("http")} className="mt-1" />
                  <div className="flex-1 space-y-2">
                    <div className="text-[13px] font-semibold">Remote Streamable HTTP MCP</div>
                    <Input placeholder="https://example.com/mcp" value={serverUrl} onChange={(e) => setServerUrl(e.target.value)} />
                  </div>
                </label>

                <label
                  className={cn(
                    "flex items-start gap-3 rounded-[10px] border p-3.5 cursor-pointer",
                    method === "stdio" ? "border-2 border-[var(--accent)] bg-[var(--bg-secondary)]" : "border-[var(--border)]"
                  )}
                >
                  <input type="radio" checked={method === "stdio"} onChange={() => setMethod("stdio")} className="mt-1" />
                  <div className="flex-1 space-y-2">
                    <div className="text-[13px] font-semibold">Local stdio MCP command</div>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <Input placeholder="Executable (e.g., python)" value={command} onChange={(e) => setCommand(e.target.value)} />
                      <Input placeholder="Arguments" value={argsText} onChange={(e) => setArgsText(e.target.value)} />
                    </div>
                  </div>
                </label>
              </>
            )}

            <label
              className={cn(
                "flex items-start gap-3 rounded-[10px] border p-3.5 cursor-pointer",
                method === "json" ? "border-2 border-[var(--accent)] bg-[var(--bg-secondary)]" : "border-[var(--border)]"
              )}
            >
              <input type="radio" checked={method === "json"} onChange={() => setMethod("json")} className="mt-1" />
              <div className="flex-1 space-y-2">
                <div className="text-[13px] font-semibold">Import MCP Configuration JSON</div>
                <div className="text-[12px] text-[var(--text-muted)]">
                  Paste an existing <code className="font-mono">mcpServers</code> JSON block.
                </div>
                {method === "json" && (
                  <div className="space-y-2 pt-1">
                    <Textarea rows={4} value={jsonConfig} onChange={(e) => setJsonConfig(e.target.value)} />
                    <Button variant="secondary" size="sm" onClick={() => void validateJson()} disabled={busy}>
                      Validate JSON
                    </Button>
                    {previews && (
                      <div className="space-y-1 rounded-[8px] border border-[var(--border)] bg-[var(--bg)] p-2.5 text-[12px]">
                        {previews.map((p) => (
                          <div key={p.name} className="flex items-center justify-between">
                            <span className="font-mono">{p.name}</span>
                            <Badge tone={p.valid ? "success" : "danger"}>{p.valid ? p.transport_type : p.error || "Invalid"}</Badge>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </label>
          </div>
        )}

        {/* Step 4: Authorize & Permissions */}
        {step === 4 && (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--accent-soft)]">
                <KeyRound className="h-5 w-5 text-[var(--accent-secondary)]" />
              </div>
              <div>
                <h3 className="text-[16px] font-semibold">Credentials &amp; permissions</h3>
                <p className="text-[12px] text-[var(--text-muted)]">
                  Default is read-only least-privilege. Never enter banking passwords, PINs, or OTPs.
                </p>
              </div>
            </div>

            {method === "oauth" && (
              <div className="space-y-1">
                <label className="text-[12px] font-medium">API token / OAuth access token (optional now — or add later / sign in via Google)</label>
                <Input
                  type="password"
                  autoComplete="off"
                  placeholder="Paste token (stored only in Windows Credential Manager)"
                  value={tokenSecret}
                  onChange={(e) => setTokenSecret(e.target.value)}
                  className="font-mono text-[12px]"
                />
              </div>
            )}

            <div className="divide-y divide-[var(--border)] rounded-[10px] border border-[var(--border)]">
              <label className="flex items-center justify-between gap-3 p-3.5 cursor-pointer">
                <div>
                  <div className="text-[13px] font-semibold">Read-only access (Recommended)</div>
                  <div className="text-[12px] text-[var(--text-muted)]">Blocks write/send/delete/deploy actions completely</div>
                </div>
                <input type="radio" checked={permissionMode === "read_only"} onChange={() => setPermissionMode("read_only")} />
              </label>
              <label className="flex items-center justify-between gap-3 p-3.5 cursor-pointer">
                <div>
                  <div className="text-[13px] font-semibold">Allow writes with human approval</div>
                  <div className="text-[12px] text-[var(--text-muted)]">Every write, send, DNS change, or deploy needs one-click approval</div>
                </div>
                <input
                  type="radio"
                  checked={permissionMode === "approval_required"}
                  onChange={() => setPermissionMode("approval_required")}
                />
              </label>
            </div>

            {(method === "stdio" || method === "json") && (
              <label className="flex items-start gap-2 rounded-[8px] border border-[var(--warning-dot)]/40 bg-[var(--warning-bg)] p-3 text-[12px] text-[var(--warning)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={userApprovedCmd}
                  onChange={(e) => setUserApprovedCmd(e.target.checked)}
                  className="mt-0.5"
                />
                <span>I explicitly trust and approve running local stdio commands in this config (leave unchecked to save safely without executing).</span>
              </label>
            )}
          </div>
        )}

        {/* Step 5: Preview & Confirm */}
        {step === 5 && (
          <div className="space-y-4">
            <h3 className="text-[16px] font-semibold">Confirm connection path</h3>
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)] p-4 text-[12.5px]">
              <div className="min-w-0">
                <div className="text-[10.5px] uppercase tracking-[0.06em] text-[var(--text-muted)]">Account</div>
                <div className="truncate font-mono font-medium">{email.trim() || "(entered after OAuth)"}</div>
              </div>
              <span className="text-[var(--text-muted)]">→</span>
              <div className="min-w-0">
                <div className="text-[10.5px] uppercase tracking-[0.06em] text-[var(--text-muted)]">Integration</div>
                <div className="truncate font-semibold">{selectedProvider?.name ?? "Custom MCP"}</div>
              </div>
              <span className="text-[var(--text-muted)]">→</span>
              <div>
                <div className="text-[10.5px] uppercase tracking-[0.06em] text-[var(--text-muted)]">Gateway</div>
                <div className="font-semibold">OmniMCP</div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 text-[12px]">
              <Badge tone="neutral">{permissionMode === "read_only" ? "Read-only" : "Approval required"}</Badge>
              {selectedTags.map((t) => (
                <Badge key={t} tone="info">{t}</Badge>
              ))}
            </div>
          </div>
        )}

        {/* Step 6: Done */}
        {step === 6 && (
          <div className="flex flex-col items-center gap-4 py-4 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-[var(--healthy-bg)]">
              <CheckCircle2 className="h-6 w-6 text-[var(--healthy)]" />
            </div>
            <div>
              <h3 className="text-[18px] font-semibold">Connection saved</h3>
              <p className="mt-1 text-[13px] text-[var(--text-muted)]">
                <strong className="text-[var(--text)]">{createdLabel}</strong> is registered with {createdTools} tools in OmniMCP.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              {isGoogleOAuth && createdId && (
                <Button variant="secondary" onClick={() => void launchGoogleOAuth()}>
                  Sign in with Google
                </Button>
              )}
              {onGoToTools && (
                <Button variant="secondary" onClick={() => { onClose(); onGoToTools(); }}>
                  Inspect Tools
                </Button>
              )}
              <Button variant="primary" onClick={onClose}>
                Back to Connections
              </Button>
            </div>
          </div>
        )}

        {step < 6 && (
          <footer className="flex items-center justify-between border-t border-[var(--border)] pt-4">
            <Button variant="outline" disabled={step === 1} onClick={() => setStep((s) => Math.max(1, s - 1) as Step)}>
              Back
            </Button>
            {step < 5 ? (
              <Button variant="primary" onClick={() => setStep((s) => Math.min(5, s + 1) as Step)}>
                Continue
              </Button>
            ) : (
              <Button variant="primary" disabled={busy} onClick={() => void submit()}>
                {busy ? "Saving…" : "Save Connection"}
              </Button>
            )}
          </footer>
        )}
      </div>
    </Dialog>
  );
}
