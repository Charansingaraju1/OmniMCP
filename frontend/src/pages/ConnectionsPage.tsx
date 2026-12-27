import { useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  Check,
  GitFork,
  Grid3x3,
  KeyRound,
  Link2Off,
  List,
  MoreHorizontal,
  Pause,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Star,
  Trash2,
  X,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import { cn, formatRelativeTime } from "../lib/utils";
import type { Connection, NavSection, Provider, UsageSummary, WorkflowTemplate, Workspace } from "../types";
import {
  ACTIVITY_TAG_COLORS,
  PRIMARY_ROLE_COLOR,
  connectionAccentColor,
  connectionTags,
  isPrimaryConnection,
  primaryIdentity,
} from "../types";
import { AccountListView } from "../components/connections/AccountListView";
import { ConnectionMap, type SelectedNode } from "../components/connections/ConnectionMap";
import { ProviderIcon } from "../components/common/ProviderIcon";
import { StatusBadge } from "../components/common/StatusBadge";
import { Badge, Button, Card, Dialog, Input, Select } from "../components/ui/primitives";

type ViewMode = "map" | "list" | "grid";

function connPill(conn: Connection): { label: string; tone: "success" | "warning" | "danger" | "neutral" | "mock" } {
  if (!conn.enabled || conn.status === "disabled") return { label: "Disabled", tone: "neutral" };
  if (conn.status === "error") return { label: "Error", tone: "danger" };
  if (conn.status === "expired" || conn.status === "warning") return { label: "Expiring", tone: "warning" };
  if (conn.is_mock) return { label: "Demo", tone: "mock" };
  return { label: "Real · Connected", tone: "success" };
}

export function ConnectionsPage({
  connections,
  providers,
  usage,
  workflows,
  activityTags,
  savedPositions,
  onSavePositions,
  onChanged,
  onAddConnection,
  onAddForAccount,
  onNavigate,
}: {
  connections: Connection[];
  providers: Provider[];
  workspaces?: Workspace[];
  usage: UsageSummary | null;
  workflows: WorkflowTemplate[];
  activityTags: string[];
  savedPositions?: Record<string, { x: number; y: number }>;
  onSavePositions?: (positions: Record<string, { x: number; y: number }>) => void;
  onChanged: () => void;
  onAddConnection: () => void;
  onAddForAccount: (identity: string, providerId?: string) => void;
  onNavigate: (section: NavSection) => void;
}) {
  const [viewMode, setViewMode] = useState<ViewMode>("map");
  const [search, setSearch] = useState("");
  const [providerFilter, setProviderFilter] = useState("");
  const [tagFilter, setTagFilter] = useState("");
  const [showWorkflows, setShowWorkflows] = useState(false);
  const [selected, setSelected] = useState<SelectedNode | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [checkingAll, setCheckingAll] = useState(false);
  const [feedback, setFeedback] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const [activeConnId, setActiveConnId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [credDraft, setCredDraft] = useState("");

  const activeConn = useMemo(
    () => connections.find((c) => c.id === activeConnId) ?? null,
    [connections, activeConnId]
  );

  const filtered = useMemo(
    () =>
      connections.filter((c) => {
        if (providerFilter && c.provider_id !== providerFilter) return false;
        if (tagFilter === "__primary__" && !isPrimaryConnection(c)) return false;
        if (tagFilter && tagFilter !== "__primary__" && !connectionTags(c).includes(tagFilter)) return false;
        const q = search.trim().toLowerCase();
        if (!q) return true;
        return (
          c.display_name.toLowerCase().includes(q) ||
          c.account_alias.toLowerCase().includes(q) ||
          primaryIdentity(c).toLowerCase().includes(q) ||
          c.provider_name.toLowerCase().includes(q) ||
          connectionTags(c).some((t) => t.toLowerCase().includes(q))
        );
      }),
    [connections, providerFilter, tagFilter, search]
  );

  async function runAction(id: string, fn: () => Promise<string>) {
    setBusyId(id);
    setFeedback(null);
    try {
      const msg = await fn();
      setFeedback({ tone: "info", text: msg });
      onChanged();
    } catch (err) {
      setFeedback({ tone: "error", text: err instanceof ApiError ? err.message : "Action failed." });
    } finally {
      setBusyId(null);
    }
  }

  async function runCheckAll() {
    setCheckingAll(true);
    setFeedback(null);
    try {
      const res = await api.healthCheckAll();
      const ok = res.filter((r) => r.healthy).length;
      setFeedback({ tone: "info", text: `Health check complete: ${ok} healthy, ${res.length - ok} need attention.` });
      onChanged();
    } catch (err) {
      setFeedback({ tone: "error", text: err instanceof ApiError ? err.message : "Health check failed." });
    } finally {
      setCheckingAll(false);
    }
  }

  function openInspector(conn: Connection) {
    setActiveConnId(conn.id);
    setRenameDraft(conn.display_name);
    setCredDraft("");
  }

  const hasConnections = filtered.length > 0;

  return (
    <div className="flex flex-col gap-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-semibold leading-8 tracking-[-0.4px]">Connections</h1>
          <p className="mt-0.5 text-[13px] text-[var(--text-muted)]">
            Manage connected accounts, credentials, and tools.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" disabled={checkingAll} onClick={() => void runCheckAll()}>
            <Activity className="h-3.5 w-3.5" /> {checkingAll ? "Checking…" : "Check All"}
          </Button>
          <Button variant="primary" size="md" onClick={onAddConnection}>
            <Plus className="h-[18px] w-[18px]" />
            Add Connection
          </Button>
        </div>
      </div>

      {feedback && (
        <div
          className={cn(
            "rounded-[8px] border px-3.5 py-2 text-[12px]",
            feedback.tone === "error"
              ? "border-[var(--danger)]/40 bg-[var(--danger-bg)] text-[var(--danger)]"
              : "border-[var(--healthy)]/30 bg-[var(--healthy-bg)] text-[var(--healthy)]"
          )}
        >
          {feedback.text}
        </div>
      )}

      {/* Filter & View Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-1 flex-wrap items-center gap-3">
          <div className="relative w-64 max-w-full">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            <Input
              type="search"
              placeholder="Search account, email, or app..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9 py-1.5 text-[13px]"
            />
          </div>
          <Select
            aria-label="Filter by provider"
            value={providerFilter}
            onChange={(e) => setProviderFilter(e.target.value)}
            className="w-44 py-1.5 text-[13px]"
          >
            <option value="">All Providers ({providers.length})</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by activity tag"
            value={tagFilter}
            onChange={(e) => setTagFilter(e.target.value)}
            className="w-52 py-1.5 text-[13px]"
          >
            <option value="">All Activities</option>
            <option value="__primary__">★ Primary defaults only</option>
            {activityTags.map((tag) => (
              <option key={tag} value={tag}>
                {tag}
              </option>
            ))}
          </Select>
          <Button variant="outline" size="sm" onClick={() => setShowWorkflows((v) => !v)}>
            {showWorkflows ? "Hide Workflows" : "Workflow Packs"}
          </Button>
        </div>

        {/* Map View | List View | Grid Toggle */}
        <div className="inline-flex rounded-[8px] border border-[var(--border)] bg-[var(--surface)] p-0.5">
          {(
            [
              ["map", "Map View", GitFork],
              ["list", "List View", List],
              ["grid", "Grid", Grid3x3],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              type="button"
              onClick={() => setViewMode(id)}
              className={cn(
                "relative inline-flex items-center gap-1.5 rounded-[6px] px-2.5 py-1 text-[12px] font-medium cursor-pointer transition-colors",
                viewMode === id ? "text-[var(--accent-ink)]" : "text-[var(--text-muted)] hover:text-[var(--text)]"
              )}
            >
              {viewMode === id && (
                <motion.span
                  layoutId="conn-view-pill"
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                  className="absolute inset-0 rounded-[6px] bg-[var(--accent-soft)]"
                />
              )}
              <Icon className="relative z-10 h-3.5 w-3.5" />
              <span className="relative z-10">{label}</span>
            </button>
          ))}
        </div>
      </div>

      {showWorkflows && workflows.length > 0 && (
        <section className="space-y-2.5" aria-label="Activity workflow packs">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-[var(--text-muted)]">
            <span className="font-semibold text-[var(--text)]">
              Configurable Activity Workflows (never replace email identities)
            </span>
            <span>Uses real connected accounts + documented manual handoffs</span>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {workflows.map((wf) => (
              <Card key={wf.id} className="flex h-full flex-col justify-between gap-2.5 p-4 text-[12px]">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--text)]">{wf.title}</span>
                    <Badge tone={wf.connected_providers.length > 0 ? "success" : "neutral"}>
                      {wf.ready_ratio}
                    </Badge>
                  </div>
                  <p className="text-[var(--text-muted)]">{wf.summary}</p>
                  <div className="pt-1 text-[11px] text-[var(--text-muted)]">
                    <strong className="text-[var(--text-secondary)]">Safety:</strong> {wf.safety_note}
                  </div>
                  {(wf.primary_fallbacks?.length ?? 0) > 0 && (
                    <div className="flex flex-wrap gap-1 pt-1">
                      {wf.primary_fallbacks!.map((pf) => (
                        <span
                          key={pf.id}
                          className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium text-white"
                          style={{ backgroundColor: PRIMARY_ROLE_COLOR }}
                        >
                          <Star className="h-2.5 w-2.5 fill-current" />
                          {pf.provider_id}: {pf.display_name} (Primary)
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <div className="flex items-center justify-between border-t border-[var(--border)] pt-2">
                  <button
                    type="button"
                    onClick={() => setTagFilter(tagFilter === wf.tag ? "" : wf.tag)}
                    className="text-[11px] font-medium text-[var(--accent-secondary)] hover:underline cursor-pointer"
                  >
                    {tagFilter === wf.tag ? "Clear filter" : `Filter '${wf.tag}'`}
                  </button>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {wf.tagged_connections.length} tagged
                  </span>
                </div>
              </Card>
            ))}
          </div>
        </section>
      )}

      {/* MAP VIEW (4-column Account -> Apps & MCP -> OmniMCP -> AI Clients) + Inspector */}
      {hasConnections && viewMode === "map" && (
        <div className={cn("grid gap-4", selected ? "lg:grid-cols-12" : "grid-cols-1")}>
          <div className={selected ? "lg:col-span-8" : ""}>
            <ConnectionMap
              connections={filtered}
              usage={usage}
              selected={selected}
              savedPositions={savedPositions}
              onSavePositions={onSavePositions}
              onSelect={setSelected}
              onAddForAccount={(identity) => onAddForAccount(identity)}
            />
          </div>

          {selected && (
            <Card className="h-fit space-y-4 p-4 lg:col-span-4">
              <div className="flex items-start justify-between gap-2 border-b border-[var(--border)] pb-3">
                <div className="min-w-0">
                  <div className="text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
                    {selected.kind === "account"
                      ? "Account Identity"
                      : selected.kind === "app"
                        ? "Connection Details"
                        : selected.kind === "client"
                          ? "Compatible AI Client"
                          : "OmniMCP Gateway"}
                  </div>
                  <div className="mt-0.5 truncate text-[14px] font-semibold">
                    {selected.kind === "account"
                      ? selected.identity
                      : selected.kind === "app"
                        ? selected.connection.display_name
                        : selected.kind === "client"
                          ? selected.name
                          : "OmniMCP Core"}
                  </div>
                </div>
                <Button variant="ghost" size="icon" aria-label="Close inspector" onClick={() => setSelected(null)}>
                  <X className="h-3.5 w-3.5" />
                </Button>
              </div>

              {selected.kind === "account" && (
                <div className="space-y-3 text-[12px]">
                  <p className="text-[var(--text-muted)]">
                    {selected.connections.length} integration(s) connected under this identity.
                  </p>
                  <div className="space-y-1.5">
                    {selected.connections.map((c) => (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => setSelected({ kind: "app", connection: c })}
                        className="flex w-full items-center justify-between rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] px-3 py-2 text-left hover:border-[var(--border-strong)] cursor-pointer"
                      >
                        <span className="truncate font-medium">{c.display_name}</span>
                        <StatusBadge status={c.enabled ? c.status : "disabled"} />
                      </button>
                    ))}
                  </div>
                  <Button variant="primary" size="sm" className="w-full" onClick={() => onAddForAccount(selected.identity)}>
                    <Plus className="h-3.5 w-3.5" /> Add app to this account
                  </Button>
                </div>
              )}

              {selected.kind === "app" && (() => {
                const c = connections.find((x) => x.id === selected.connection.id) ?? selected.connection;
                const isPrim = isPrimaryConnection(c);
                const cTags = connectionTags(c);
                return (
                  <div className="space-y-3 text-[12px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge status={c.enabled ? c.status : "disabled"} />
                      {isPrim && (
                        <span
                          className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-semibold text-white"
                          style={{ backgroundColor: PRIMARY_ROLE_COLOR }}
                        >
                          <Star className="h-2.5 w-2.5 fill-current" /> Primary
                        </span>
                      )}
                      {c.is_mock && <Badge tone="mock">Demo</Badge>}
                    </div>

                    <div className="space-y-1.5 rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)]/60 p-2.5">
                      <button
                        type="button"
                        disabled={busyId === c.id}
                        onClick={() =>
                          void runAction(c.id, async () => {
                            await api.updateConnection(c.id, { is_primary: !isPrim });
                            return !isPrim
                              ? `${c.display_name} is now Primary default for ${c.provider_name} across College, YouTube, Stickman, etc.`
                              : `Removed Primary default from ${c.display_name}.`;
                          })
                        }
                        className="flex w-full items-center justify-center gap-1.5 rounded-[7px] border px-2.5 py-1.5 text-[11.5px] font-semibold cursor-pointer transition-colors"
                        style={
                          isPrim
                            ? { backgroundColor: PRIMARY_ROLE_COLOR, borderColor: PRIMARY_ROLE_COLOR, color: "#fff" }
                            : { borderColor: `${PRIMARY_ROLE_COLOR}88`, color: PRIMARY_ROLE_COLOR }
                        }
                      >
                        <Star className={cn("h-3.5 w-3.5", isPrim && "fill-current")} />
                        {isPrim ? "Primary default (click to unset)" : "Set as Primary (shared default)"}
                      </button>
                      <p className="text-[10.5px] text-[var(--text-muted)]">
                        AI apps use your Primary {c.provider_name} automatically for College, YouTube, Stickman, etc. unless you specify another account.
                      </p>
                      <div className="flex flex-wrap gap-1 pt-1">
                        {activityTags.map((tag) => {
                          const on = cTags.includes(tag);
                          const color = ACTIVITY_TAG_COLORS[tag] ?? "#6B7280";
                          return (
                            <button
                              key={tag}
                              type="button"
                              disabled={busyId === c.id}
                              onClick={() => {
                                const next = on ? cTags.filter((t) => t !== tag) : [...cTags, tag];
                                void runAction(c.id, async () => {
                                  await api.updateConnection(c.id, { activity_tags: next });
                                  return `Updated role tags on ${c.display_name}.`;
                                });
                              }}
                              className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium cursor-pointer"
                              style={
                                on
                                  ? { backgroundColor: color, borderColor: color, color: "#fff" }
                                  : { borderColor: `${color}66`, color }
                              }
                            >
                              {tag}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div className="space-y-1 text-[var(--text-muted)]">
                      <div>Identity: <strong className="text-[var(--text)]">{primaryIdentity(c)}</strong></div>
                      <div>Tools: <strong className="text-[var(--text)]">{c.tool_count}</strong></div>
                      <div>Last active: {formatRelativeTime(c.last_successful_at)}</div>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <Button variant="outline" size="sm" onClick={() => openInspector(c)}>
                        <KeyRound className="h-3 w-3" /> Credentials / Rename
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busyId === c.id}
                        onClick={() =>
                          void runAction(c.id, async () => {
                            const r = await api.testConnection(c.id);
                            return `${c.display_name}: ${r.message}`;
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
                          void runAction(c.id, async () => {
                            await api.reconnectConnection(c.id);
                            return `Reconnected ${c.display_name}.`;
                          })
                        }
                      >
                        <RotateCcw className="h-3 w-3" /> Reconnect
                      </Button>
                      {c.transport_type === "stdio" && !c.user_approved_command && (
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={() =>
                            void runAction(c.id, async () => {
                              await api.approveCommand(c.id);
                              return `Approved command for ${c.display_name}.`;
                            })
                          }
                        >
                          <ShieldCheck className="h-3 w-3" /> Approve Cmd
                        </Button>
                      )}
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          void runAction(c.id, async () => {
                            await api.updateConnection(c.id, { enabled: !c.enabled });
                            return `${c.enabled ? "Disabled" : "Enabled"} ${c.display_name}.`;
                          })
                        }
                      >
                        {c.enabled ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                        {c.enabled ? "Disable" : "Enable"}
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => onNavigate("tools")}>
                        Inspect {c.tool_count} tools
                      </Button>
                    </div>
                    <div className="border-t border-[var(--border)] pt-3">
                      <Button
                        variant="danger"
                        size="sm"
                        className="w-full"
                        onClick={() => {
                          if (!window.confirm(`Remove '${c.display_name}' and delete its vault credential?`)) return;
                          void runAction(c.id, async () => {
                            await api.removeConnection(c.id);
                            setSelected(null);
                            return `Removed ${c.display_name}.`;
                          });
                        }}
                      >
                        <Trash2 className="h-3 w-3" /> Remove connection
                      </Button>
                    </div>
                  </div>
                );
              })()}

              {selected.kind === "gateway" && (
                <div className="space-y-3 text-[12px]">
                  <p className="text-[var(--text-muted)]">
                    Single local MCP endpoint serving every enabled connection without separate AI client entries.
                  </p>
                  <code className="block rounded-[8px] border border-[var(--border)] bg-[var(--bg)] p-2.5 text-[11px]">
                    http://127.0.0.1:8000/mcp
                  </code>
                  <Button variant="secondary" size="sm" className="w-full" onClick={() => onNavigate("mcp-servers")}>
                    Open Connect to AI setup
                  </Button>
                </div>
              )}

              {selected.kind === "client" && (
                <div className="space-y-3 text-[12px]">
                  <p className="text-[var(--text-muted)]">
                    Config file: <code className="font-mono text-[var(--text)]">{selected.format}</code>
                  </p>
                  <p className="text-[var(--text-muted)]">
                    Active session status is not inferred — copy the generated secret-free config from MCP Servers to connect once.
                  </p>
                  <Button variant="secondary" size="sm" className="w-full" onClick={() => onNavigate("mcp-servers")}>
                    View {selected.name} config
                  </Button>
                </div>
              )}
            </Card>
          )}
        </div>
      )}

      {/* LIST VIEW (Tabbed Account List View) */}
      {hasConnections && viewMode === "list" && (
        <AccountListView
          connections={filtered}
          providers={providers}
          busyId={busyId}
          onRunAction={runAction}
          onAddForAccount={onAddForAccount}
          onNavigate={onNavigate}
        />
      )}

      {/* GRID VIEW */}
      {hasConnections && viewMode === "grid" && (
        <section className="grid grid-cols-1 items-stretch gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((conn) => {
            const pill = connPill(conn);
            const roleAccent = connectionAccentColor(conn);
            const isPrim = isPrimaryConnection(conn);
            const cTags = connectionTags(conn);
            return (
              <Card
                key={conn.id}
                style={roleAccent ? { borderLeftColor: roleAccent, borderLeftWidth: 4 } : undefined}
                className={cn("flex h-full flex-col justify-between gap-3 p-4", !conn.enabled && "opacity-75")}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[8px] bg-[var(--bg-secondary)]">
                      <ProviderIcon providerId={conn.provider_id} className="h-5 w-5 text-[var(--accent-secondary)]" />
                    </div>
                    <div className="min-w-0">
                      <h2 className="truncate text-[15px] font-semibold" title={conn.display_name}>
                        {conn.display_name}
                      </h2>
                      <p className="truncate text-[12.5px] text-[var(--text-muted)]" title={primaryIdentity(conn)}>
                        {primaryIdentity(conn)}
                      </p>
                    </div>
                  </div>
                  <Badge tone={pill.tone}>{pill.label}</Badge>
                </div>

                {(isPrim || cTags.length > 0) && (
                  <div className="flex flex-wrap gap-1">
                    {isPrim && (
                      <span
                        className="inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[10px] font-semibold text-white"
                        style={{ backgroundColor: PRIMARY_ROLE_COLOR }}
                      >
                        <Star className="h-2.5 w-2.5 fill-current" /> Primary
                      </span>
                    )}
                    {cTags.map((tag) => (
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

                <div className="flex items-center justify-between text-[12px] text-[var(--text-muted)]">
                  <span>{conn.integration_type === "external_mcp" ? `MCP · ${conn.transport_type}` : "Native API"}</span>
                  <span>
                    {conn.tool_count} {conn.tool_count === 1 ? "tool" : "tools"}
                    {conn.is_mock ? " (mock)" : ""}
                  </span>
                </div>

                <footer className="flex items-center justify-between border-t border-[var(--border)] pt-3">
                  <button
                    type="button"
                    disabled={busyId === conn.id}
                    onClick={() =>
                      void runAction(conn.id, async () => {
                        await api.reconnectConnection(conn.id);
                        return `Reconnected ${conn.display_name}.`;
                      })
                    }
                    className={
                      pill.tone === "warning"
                        ? "rounded-[6px] bg-[var(--warning-bg)] px-2.5 py-1 text-[12px] font-medium text-[var(--warning)] cursor-pointer"
                        : "text-[12px] font-medium text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
                    }
                  >
                    {pill.tone === "warning" ? "Reconnect Now" : "Reconnect"}
                  </button>
                  <button
                    type="button"
                    aria-label={`Manage ${conn.display_name}`}
                    onClick={() => openInspector(conn)}
                    className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] cursor-pointer"
                  >
                    <MoreHorizontal className="h-[18px] w-[18px]" />
                  </button>
                </footer>
              </Card>
            );
          })}
        </section>
      )}

      {/* EMPTY STATE */}
      {!hasConnections && (
        <Card className="flex flex-col items-center justify-center gap-3 p-8 text-center">
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[var(--surface-muted)]">
            <Link2Off className="h-5 w-5 text-[var(--text-muted)]" />
          </div>
          <div>
            <h2 className="text-[15px] font-semibold">No connections match yet</h2>
            <p className="mt-1 max-w-md text-[13px] text-[var(--text-muted)]">
              Connect an account or MCP server to expose tools through OmniMCP.
            </p>
          </div>
          <Button variant="primary" size="md" onClick={onAddConnection}>
            <Plus className="h-[18px] w-[18px]" />
            Add First Connection
          </Button>
        </Card>
      )}

      {/* Connection Credentials / Rename Modal */}
      <Dialog
        open={Boolean(activeConn)}
        onClose={() => setActiveConnId(null)}
        title={activeConn?.display_name ?? "Connection"}
        description={activeConn ? `${primaryIdentity(activeConn)} · ${activeConn.workspace_name}` : ""}
      >
        {activeConn && (
          <div className="space-y-4 text-[13px]">
            <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-[var(--text-muted)]">
              <Badge tone={connPill(activeConn).tone}>{connPill(activeConn).label}</Badge>
              <span>Last active: {formatRelativeTime(activeConn.last_successful_at)}</span>
            </div>

            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (!renameDraft.trim()) return;
                void runAction(activeConn.id, async () => {
                  await api.updateConnection(activeConn.id, { display_name: renameDraft.trim() });
                  return `Renamed to ${renameDraft.trim()}.`;
                });
              }}
            >
              <Input value={renameDraft} onChange={(e) => setRenameDraft(e.target.value)} aria-label="Connection label" />
              <Button type="submit" variant="secondary" size="sm" disabled={busyId === activeConn.id}>
                <Pencil className="h-3.5 w-3.5" /> Rename
              </Button>
            </form>

            <div className="space-y-2 rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] p-3">
              <div className="flex items-center justify-between text-[12px]">
                <span className="flex items-center gap-1.5 font-medium">
                  <KeyRound className="h-3.5 w-3.5" /> Credential / API token
                </span>
                <span className="font-mono text-[11px] text-[var(--text-muted)]">
                  {typeof activeConn.config_json?.credential_hint === "string"
                    ? activeConn.config_json.credential_hint
                    : activeConn.has_credential
                      ? "OS vault stored"
                      : "Not set"}
                </span>
              </div>
              <form
                className="flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (credDraft.trim().length < 4) return;
                  void runAction(activeConn.id, async () => {
                    await api.setCredential(activeConn.id, { token_or_key: credDraft.trim() });
                    setCredDraft("");
                    return `Saved credential for ${activeConn.display_name} in Windows Credential Manager.`;
                  });
                }}
              >
                <Input
                  type="password"
                  autoComplete="off"
                  placeholder="API key or token (never password/OTP)"
                  value={credDraft}
                  onChange={(e) => setCredDraft(e.target.value)}
                  className="font-mono text-[12px]"
                />
                <Button type="submit" variant="secondary" size="sm" disabled={busyId === activeConn.id || credDraft.trim().length < 4}>
                  <Check className="h-3.5 w-3.5" /> Save
                </Button>
              </form>
            </div>

            <div className="flex items-center justify-between border-t border-[var(--border)] pt-3">
              <Button
                variant="danger"
                size="sm"
                onClick={() => {
                  if (!window.confirm(`Remove '${activeConn.display_name}' and delete its vault credential?`)) return;
                  void runAction(activeConn.id, async () => {
                    await api.removeConnection(activeConn.id);
                    setActiveConnId(null);
                    return `Removed ${activeConn.display_name}.`;
                  });
                }}
              >
                <Trash2 className="h-3.5 w-3.5" /> Remove Connection
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setActiveConnId(null)}>
                <X className="h-3.5 w-3.5" /> Close
              </Button>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
