import { useEffect, useMemo, useState } from "react";
import {
  Check,
  CheckCircle2,
  KeyRound,
  Pause,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Star,
  Trash2,
  User,
  X,
} from "lucide-react";
import { api, ApiError } from "../../lib/api";
import { cn, formatRelativeTime } from "../../lib/utils";
import type { Connection, NavSection, Provider } from "../../types";
import {
  ACTIVITY_TAG_COLORS,
  PRIMARY_ROLE_COLOR,
  connectionAccentColor,
  connectionTags,
  isPrimaryConnection,
  primaryIdentity,
} from "../../types";
import { ProviderIcon } from "../common/ProviderIcon";
import { ImplementationBadge, StatusBadge, StatusDot } from "../common/StatusBadge";
import { Badge, Button, Card, Input } from "../ui/primitives";

interface AccountGroup {
  identity: string;
  nickname: string;
  subtitle: string;
  status: string;
  connections: Connection[];
}

function aggregateStatus(conns: Connection[]): string {
  if (conns.some((c) => c.enabled && c.status === "error")) return "error";
  if (conns.some((c) => c.enabled && (c.status === "expired" || c.status === "warning"))) return "warning";
  if (conns.some((c) => c.enabled && c.status === "healthy")) return "healthy";
  return "disabled";
}

export function AccountListView({
  connections,
  providers,
  busyId,
  onRunAction,
  onAddForAccount,
  onNavigate,
}: {
  connections: Connection[];
  providers: Provider[];
  busyId: string | null;
  onRunAction: (id: string, fn: () => Promise<string>) => Promise<void>;
  onAddForAccount: (identity: string, providerId?: string) => void;
  onNavigate: (section: NavSection) => void;
}) {
  const groups = useMemo<AccountGroup[]>(() => {
    const map = new Map<string, Connection[]>();
    connections.forEach((c) => {
      const id = primaryIdentity(c);
      const list = map.get(id) ?? [];
      list.push(c);
      map.set(id, list);
    });
    return Array.from(map.entries()).map(([identity, conns]) => {
      const labelPrefix = conns[0]?.display_name.includes(" — ")
        ? conns[0].display_name.split(" — ")[0]!.trim()
        : "";
      const aliases = Array.from(new Set(conns.map((c) => c.account_alias).filter(Boolean)));
      const nickname = labelPrefix || aliases.join(" · ") || identity.split("@")[0] || identity;
      const allDemo = conns.every((c) => c.is_mock);
      const subtitle = allDemo ? "Demo identity" : identity.includes("@") ? "Account email" : "Verified ID";
      return {
        identity,
        nickname,
        subtitle,
        status: aggregateStatus(conns),
        connections: conns,
      };
    });
  }, [connections]);

  const [activeIdentity, setActiveIdentity] = useState<string>("");
  const [credentialDrafts, setCredentialDrafts] = useState<Record<string, string>>({});
  const [editingId, setEditingId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");

  useEffect(() => {
    if (groups.length === 0) {
      setActiveIdentity("");
      return;
    }
    if (!groups.some((g) => g.identity === activeIdentity)) {
      setActiveIdentity(groups[0]!.identity);
    }
  }, [groups, activeIdentity]);

  const activeGroup = groups.find((g) => g.identity === activeIdentity) ?? groups[0] ?? null;

  const { availableProviders, plannedProviders } = useMemo(() => {
    const connectedIds = new Set(activeGroup?.connections.map((c) => c.provider_id) ?? []);
    const missing = providers.filter((p) => !connectedIds.has(p.id));
    return {
      availableProviders: missing.filter((p) => p.implementation_status !== "planned"),
      plannedProviders: missing.filter((p) => p.implementation_status === "planned"),
    };
  }, [activeGroup, providers]);

  if (groups.length === 0) {
    return (
      <Card className="px-6 py-12 text-center text-[13px] text-[var(--text-muted)]">
        No accounts match your filters.
      </Card>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      {/* Left rail: clean Account Tabs (username/nickname + email ID only) */}
      <div
        role="tablist"
        aria-label="Accounts"
        className="space-y-2 lg:col-span-4"
      >
        <div className="px-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
          Accounts ({groups.length})
        </div>
        {groups.map((g) => {
          const isActive = activeGroup?.identity === g.identity;
          return (
            <button
              key={g.identity}
              role="tab"
              type="button"
              aria-selected={isActive}
              onClick={() => setActiveIdentity(g.identity)}
              className={cn(
                "flex w-full items-center justify-between gap-3 rounded-[12px] border px-3.5 py-3 text-left transition-all cursor-pointer",
                isActive
                  ? "border-[var(--accent)] bg-[var(--accent-soft)]/55 shadow-[var(--shadow-soft)]"
                  : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--border-strong)] hover:bg-[var(--bg-secondary)]/50"
              )}
            >
              <div className="flex min-w-0 items-center gap-3">
                <div
                  className={cn(
                    "flex h-9 w-9 shrink-0 items-center justify-center rounded-full border",
                    isActive
                      ? "border-[var(--accent)]/40 bg-[var(--surface)] text-[var(--text)]"
                      : "border-[var(--border)] bg-[var(--bg-secondary)] text-[var(--text-secondary)]"
                  )}
                >
                  <User className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="font-display truncate text-[15px] font-semibold leading-tight text-[var(--text)]" title={g.nickname}>
                    {g.nickname}
                  </div>
                  <div className="mt-0.5 truncate font-mono text-[11.5px] text-[var(--text-muted)]" title={g.identity}>
                    {g.identity}
                  </div>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <span className="text-[11px] font-medium tabular-nums text-[var(--text-muted)]">
                  {g.connections.length}
                </span>
                <StatusDot status={g.status} />
              </div>
            </button>
          );
        })}
      </div>

      {/* Right pane: Connected apps, credential input & Not connected yet */}
      {activeGroup && (
        <div role="tabpanel" className="space-y-4 lg:col-span-8">
          <Card className="rv-spotlight p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-[20px] font-semibold tracking-[-0.02em]">
                    {activeGroup.nickname}
                  </h2>
                  <Badge tone="neutral">{activeGroup.subtitle}</Badge>
                </div>
                <div className="mt-1 font-mono text-[12.5px] text-[var(--text-secondary)] break-all">
                  {activeGroup.identity}
                </div>
                <div className="mt-2 text-[12px] text-[var(--text-muted)]">
                  {activeGroup.connections.length} connected · {availableProviders.length} available to add
                </div>
              </div>
              <Button variant="primary" size="sm" onClick={() => onAddForAccount(activeGroup.identity)}>
                <Plus className="h-3.5 w-3.5" /> Add app
              </Button>
            </div>
          </Card>

          {/* Connected apps */}
          <div className="space-y-2.5">
            <div className="flex items-center gap-2 px-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--healthy)]" />
              Connected apps ({activeGroup.connections.length})
            </div>

            {activeGroup.connections.map((c) => {
              const draft = credentialDrafts[c.id] ?? "";
              const credHint =
                typeof c.config_json?.credential_hint === "string"
                  ? c.config_json.credential_hint
                  : c.has_credential
                    ? "Stored in OS Credential Manager"
                    : "No credential stored";
              const roleAccent = connectionAccentColor(c);
              const isPrim = isPrimaryConnection(c);
              return (
                <Card
                  key={c.id}
                  style={roleAccent ? { borderLeftColor: roleAccent, borderLeftWidth: 4 } : undefined}
                  className="p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex min-w-0 items-start gap-3">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)]">
                        <ProviderIcon providerId={c.provider_id} className="h-4 w-4 text-[var(--text-secondary)]" />
                      </div>
                      <div className="min-w-0">
                        {editingId === c.id ? (
                          <form
                            className="flex flex-wrap items-center gap-1.5"
                            onSubmit={(e) => {
                              e.preventDefault();
                              const nextName = renameDraft.trim();
                              if (!nextName) return;
                              void onRunAction(c.id, async () => {
                                await api.updateConnection(c.id, { display_name: nextName });
                                setEditingId(null);
                                return `Renamed to ${nextName}.`;
                              });
                            }}
                          >
                            <Input
                              aria-label={`New name for ${c.display_name}`}
                              value={renameDraft}
                              onChange={(e) => setRenameDraft(e.target.value)}
                              className="h-8 w-52 py-1 text-[13px]"
                              autoFocus
                            />
                            <Button type="submit" variant="primary" size="sm" disabled={busyId === c.id || !renameDraft.trim()}>
                              <Check className="h-3 w-3" /> Save
                            </Button>
                            <Button type="button" variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                              <X className="h-3 w-3" /> Cancel
                            </Button>
                          </form>
                        ) : (
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-display text-[15px] font-semibold">{c.display_name}</span>
                            <button
                              type="button"
                              aria-label={`Rename ${c.display_name}`}
                              title="Rename label"
                              onClick={() => {
                                setEditingId(c.id);
                                setRenameDraft(c.display_name);
                              }}
                              className="rounded p-0.5 text-[var(--text-muted)] hover:bg-[var(--bg-secondary)] hover:text-[var(--text)] cursor-pointer"
                            >
                              <Pencil className="h-3 w-3" />
                            </button>
                            {c.is_mock && <Badge tone="mock">Demo</Badge>}
                            <StatusBadge status={c.enabled ? c.status : "disabled"} />
                          </div>
                        )}
                        <div className="mt-0.5 text-[12px] text-[var(--text-muted)]">
                          {c.integration_type === "external_mcp" ? `MCP · ${c.transport_type}` : "Native API"} ·{" "}
                          {c.tool_count} {c.tool_count === 1 ? "tool" : "tools"} ·{" "}
                          {c.permission_mode === "read_only" ? "Read-only" : "Approval required"} ·{" "}
                          {formatRelativeTime(c.last_successful_at)}
                        </div>
                        {(isPrim || connectionTags(c).length > 0) && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {isPrim && (
                              <span
                                className="inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[10px] font-semibold text-white"
                                style={{ backgroundColor: PRIMARY_ROLE_COLOR }}
                              >
                                <Star className="h-2.5 w-2.5 fill-current" /> Primary (shared)
                              </span>
                            )}
                            {connectionTags(c).map((tag) => (
                              <span
                                key={tag}
                                className="inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-medium"
                                style={{
                                  borderColor: `${ACTIVITY_TAG_COLORS[tag] ?? "#6B7280"}66`,
                                  color: ACTIVITY_TAG_COLORS[tag] ?? "#6B7280",
                                  backgroundColor: `${ACTIVITY_TAG_COLORS[tag] ?? "#6B7280"}16`,
                                }}
                              >
                                {tag}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Masked OS-vault credential input */}
                  <div className="rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)]/60 p-3 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11.5px]">
                      <span className="flex items-center gap-1.5 font-medium text-[var(--text-secondary)]">
                        <KeyRound className="h-3.5 w-3.5" /> Credential / API token
                      </span>
                      <span className="font-mono text-[11px] text-[var(--text-muted)]">{credHint}</span>
                    </div>
                    <form
                      className="flex flex-col gap-2 sm:flex-row"
                      onSubmit={(e) => {
                        e.preventDefault();
                        const trimmed = draft.trim();
                        if (trimmed.length < 4) return;
                        void onRunAction(c.id, async () => {
                          try {
                            await api.setCredential(c.id, { token_or_key: trimmed });
                            setCredentialDrafts((prev) => ({ ...prev, [c.id]: "" }));
                            return `Saved credential for ${c.display_name} in Windows Credential Manager.`;
                          } catch (err) {
                            throw err instanceof ApiError ? err : new Error("Failed to save credential.");
                          }
                        });
                      }}
                    >
                      <Input
                        type="password"
                        autoComplete="off"
                        aria-label={`Credential for ${c.display_name}`}
                        placeholder="Type API key or token (never your password or OTP)"
                        value={draft}
                        onChange={(e) => setCredentialDrafts((prev) => ({ ...prev, [c.id]: e.target.value }))}
                        className="py-1.5 text-[12px] font-mono"
                      />
                      <Button
                        type="submit"
                        variant="secondary"
                        size="sm"
                        className="shrink-0"
                        disabled={busyId === c.id || draft.trim().length < 4}
                      >
                        <ShieldCheck className="h-3.5 w-3.5" /> Save to Vault
                      </Button>
                    </form>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      Saved only in Windows Credential Manager (never in SQLite or shown back). For OAuth accounts, use Reconnect.
                    </p>
                  </div>

                  {/* Connection actions */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyId === c.id}
                      onClick={() =>
                        void onRunAction(c.id, async () => {
                          await api.updateConnection(c.id, { is_primary: !isPrim });
                          return !isPrim
                            ? `${c.display_name} is now Primary default for ${c.provider_name}.`
                            : `Unset Primary default on ${c.display_name}.`;
                        })
                      }
                    >
                      <Star className={cn("h-3 w-3", isPrim && "fill-current text-amber-500")} />
                      {isPrim ? "Primary" : "Set Primary"}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyId === c.id}
                      onClick={() =>
                        void onRunAction(c.id, async () => {
                          const res = await api.testConnection(c.id);
                          return `${c.display_name}: ${res.message}`;
                        })
                      }
                    >
                      <RefreshCw className="h-3 w-3" /> Test
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyId === c.id}
                      onClick={() =>
                        void onRunAction(c.id, async () => {
                          await api.reconnectConnection(c.id);
                          return `Reconnected ${c.display_name}.`;
                        })
                      }
                    >
                      <RotateCcw className="h-3 w-3" /> Reconnect
                    </Button>
                    {c.auth_method === "oauth2_pkce" && (
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busyId === c.id}
                        onClick={() =>
                          void onRunAction(c.id, async () => {
                            const res = await api.startGoogleOAuth(c.id);
                            window.open(res.authorization_url, "_blank", "noopener,noreferrer");
                            return "Opened Google OAuth sign-in in your browser.";
                          })
                        }
                      >
                        Sign in with Google
                      </Button>
                    )}
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyId === c.id}
                      onClick={() =>
                        void onRunAction(c.id, async () => {
                          await api.updateConnection(c.id, { enabled: !c.enabled });
                          return `${c.enabled ? "Disabled" : "Enabled"} ${c.display_name}.`;
                        })
                      }
                    >
                      {c.enabled ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                      {c.enabled ? "Disable" : "Enable"}
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => onNavigate("tools")}>
                      Inspect {c.tool_count} {c.tool_count === 1 ? "tool" : "tools"}
                    </Button>
                    <Button
                      variant="danger"
                      size="sm"
                      className="ml-auto"
                      disabled={busyId === c.id}
                      onClick={() => {
                        if (!window.confirm(`Remove '${c.display_name}' and delete its vault credential? Other accounts stay untouched.`)) return;
                        void onRunAction(c.id, async () => {
                          await api.removeConnection(c.id);
                          return `Removed ${c.display_name}.`;
                        });
                      }}
                    >
                      <Trash2 className="h-3 w-3" /> Remove
                    </Button>
                  </div>
                </Card>
              );
            })}
          </div>

          {/* Not connected yet */}
          <div className="space-y-2.5 pt-1">
            <div className="px-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
              Not connected yet ({availableProviders.length + plannedProviders.length})
            </div>

            {availableProviders.length > 0 ? (
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {availableProviders.map((prov) => (
                  <Card key={prov.id} className="flex flex-col justify-between gap-3 p-3.5">
                    <div className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-2 font-display text-[13.5px] font-semibold">
                          <ProviderIcon providerId={prov.id} className="h-4 w-4 text-[var(--text-secondary)]" />
                          {prov.name}
                        </span>
                        <ImplementationBadge status={prov.implementation_status} isMock={prov.is_mock} />
                      </div>
                      <p className="line-clamp-2 text-[11.5px] text-[var(--text-muted)]">{prov.description}</p>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="w-full"
                      onClick={() => onAddForAccount(activeGroup.identity, prov.id)}
                    >
                      <Plus className="h-3.5 w-3.5" /> Connect
                    </Button>
                  </Card>
                ))}
              </div>
            ) : (
              <div className="rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)]/50 px-3.5 py-2.5 text-[12px] text-[var(--text-muted)]">
                All currently available integrations are connected to this account.
              </div>
            )}

            {plannedProviders.length > 0 && (
              <div className="space-y-2 pt-1">
                <div className="px-1 text-[10.5px] font-medium uppercase tracking-[0.06em] text-[var(--text-muted)]">
                  Planned integrations (not active yet)
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {plannedProviders.map((prov) => (
                    <div
                      key={prov.id}
                      className="flex items-center justify-between gap-2 rounded-[10px] border border-dashed border-[var(--border)] bg-[var(--bg-secondary)]/45 px-3 py-2 opacity-65"
                    >
                      <span className="flex min-w-0 items-center gap-2 text-[12px] font-medium">
                        <ProviderIcon providerId={prov.id} className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
                        <span className="truncate">{prov.name}</span>
                      </span>
                      <Badge tone="neutral">Planned</Badge>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
