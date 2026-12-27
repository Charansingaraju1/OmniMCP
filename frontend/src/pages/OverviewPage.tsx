import { motion } from "framer-motion";
import {
  AlertCircle,
  CheckCircle2,
  ChevronRight,
  Copy,
  GitFork,
  Link2,
  Network,
  Play,
  Plus,
  Wrench,
} from "lucide-react";
import type { Connection, NavSection, Overview, Workspace } from "../types";
import { primaryIdentity } from "../types";
import { formatRelativeTime } from "../lib/utils";
import { Badge, Button, Card } from "../components/ui/primitives";
import { StatusDot } from "../components/common/StatusBadge";

export function OverviewPage({
  overview,
  connections,
  onNavigate,
  onAddConnection,
  onRunDiagnostics,
}: {
  overview: Overview | null;
  connections: Connection[];
  workspaces?: Workspace[];
  onNavigate: (section: NavSection) => void;
  onAddConnection: () => void;
  onRunDiagnostics: () => void;
}) {
  if (!overview) {
    return <div className="py-20 text-center text-[13px] text-[var(--text-muted)]">Loading OmniMCP status…</div>;
  }

  const distinctAccounts = new Set(connections.map((c) => primaryIdentity(c))).size;

  return (
    <div className="flex flex-col gap-6">
      {/* Spotlight Header Card */}
      <div className="rv-card rv-spotlight flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <h1 className="text-[24px] font-semibold leading-8 tracking-[-0.4px]">Overview</h1>
          <p className="mt-0.5 text-[13px] text-[var(--text-muted)]">
            OmniMCP local gateway status, connected accounts, and recent assistant activity.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button variant="outline" size="md" onClick={onRunDiagnostics}>
            <Network className="h-[18px] w-[18px]" />
            Check Health
          </Button>
          <Button variant="primary" size="md" onClick={onAddConnection}>
            <Plus className="h-[18px] w-[18px]" />
            Add Connection
          </Button>
        </div>
      </div>

      {/* 4-column Genuine Metrics Grid */}
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <Card className="flex h-full flex-col justify-between gap-2 p-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="text-[13px] font-semibold text-[var(--text-muted)]">Connected Accounts</h2>
            <Network className="h-[18px] w-[18px] text-[var(--text-muted)]" />
          </header>
          <div>
            <p className="text-[24px] font-semibold leading-8 tracking-[-0.4px] tabular-nums">
              {distinctAccounts}
            </p>
            <p className="mt-1 text-[13px] text-[var(--text-muted)]">
              {overview.total_connections} app connection{overview.total_connections === 1 ? "" : "s"} · {overview.connected_providers} providers
            </p>
          </div>
        </Card>

        <Card className="flex h-full flex-col justify-between gap-2 p-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="text-[13px] font-semibold text-[var(--text-muted)]">Healthy Connections</h2>
            <CheckCircle2 className="h-[18px] w-[18px] text-[var(--healthy-dot)]" />
          </header>
          <div>
            <p className="text-[24px] font-semibold leading-8 tracking-[-0.4px] tabular-nums">
              {overview.healthy_connections}
            </p>
            <p className="mt-1 text-[13px] text-[var(--text-muted)]">
              {overview.disabled_connections} disabled · {overview.mock_connections} demo
            </p>
          </div>
        </Card>

        <Card className="flex h-full flex-col justify-between gap-2 p-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="text-[13px] font-semibold text-[var(--text-muted)]">Needs Attention</h2>
            <AlertCircle className="h-[18px] w-[18px] text-[var(--warning-dot)]" />
          </header>
          <div>
            <p className="text-[24px] font-semibold leading-8 tracking-[-0.4px] tabular-nums">
              {overview.attention_connections}
            </p>
            <p className="mt-1 text-[13px] text-[var(--text-muted)]">
              {overview.pending_approvals} approval{overview.pending_approvals === 1 ? "" : "s"} pending
            </p>
          </div>
        </Card>

        <Card className="flex h-full flex-col justify-between gap-2 p-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="text-[13px] font-semibold text-[var(--text-muted)]">Available MCP Tools</h2>
            <Wrench className="h-[18px] w-[18px] text-[var(--accent-secondary)]" />
          </header>
          <div>
            <p className="text-[24px] font-semibold leading-8 tracking-[-0.4px] tabular-nums">
              {overview.available_tools}
            </p>
            <p className="mt-1 text-[13px] text-[var(--text-muted)]">
              {overview.total_recorded_calls} recorded call{overview.total_recorded_calls === 1 ? "" : "s"}
            </p>
          </div>
        </Card>
      </motion.section>

      {/* Connection Health & Quick Actions Split */}
      <section className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
        <Card className="flex flex-col gap-3 p-4 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-[15px] font-semibold">Connection Health</h2>
            <button
              type="button"
              onClick={() => onNavigate("connections")}
              className="text-[12px] font-medium text-[var(--accent-ink)] hover:underline cursor-pointer"
            >
              Open map
            </button>
          </div>
          <div className="divide-y divide-[var(--border)]">
            {connections.slice(0, 6).map((conn) => {
              const needsAttention = conn.enabled && (conn.status === "expired" || conn.status === "warning" || conn.status === "error");
              return (
                <div key={conn.id} className="flex items-center justify-between gap-3 py-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <StatusDot status={conn.enabled ? conn.status : "disabled"} />
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-semibold">
                        {primaryIdentity(conn)}
                      </p>
                      <p className="truncate text-[12px] text-[var(--text-muted)]">
                        {conn.display_name} · {conn.tool_count} tools
                        {conn.is_mock ? " · Demo" : ""}
                      </p>
                    </div>
                  </div>
                  {needsAttention ? (
                    <Button variant="secondary" size="sm" onClick={() => onNavigate("connections")}>
                      Reconnect
                    </Button>
                  ) : (
                    <Badge tone={conn.enabled ? "success" : "neutral"}>
                      {conn.enabled ? "Healthy" : "Disabled"}
                    </Badge>
                  )}
                </div>
              );
            })}
            {connections.length === 0 && (
              <p className="py-6 text-center text-[13px] text-[var(--text-muted)]">
                No connections added yet. Click Add Connection to connect your first account.
              </p>
            )}
          </div>
        </Card>

        <Card className="flex flex-col gap-3 p-4">
          <h2 className="text-[15px] font-semibold">Quick Actions</h2>
          <div className="flex flex-col gap-2">
            {(
              [
                ["Add Connection", Link2, onAddConnection, true],
                ["Open Connection Map", GitFork, () => onNavigate("connections"), false],
                ["Configure AI client", Copy, () => onNavigate("mcp-servers"), false],
                ["Inspect & test tools", Play, () => onNavigate("tools"), false],
              ] as const
            ).map(([label, Icon, action, accent]) => (
              <button
                key={label}
                type="button"
                onClick={action}
                className="flex items-center justify-between rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] p-3 text-left transition-colors hover:border-[var(--accent)] cursor-pointer"
              >
                <span className="flex items-center gap-3 text-[13px]">
                  <Icon className={`h-[18px] w-[18px] ${accent ? "text-[var(--accent-secondary)]" : "text-[var(--text-muted)]"}`} />
                  {label}
                </span>
                <ChevronRight className="h-4 w-4 text-[var(--text-muted)]" />
              </button>
            ))}
          </div>
        </Card>
      </section>

      {/* Recent Activity Table */}
      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[15px] font-semibold">Recent Activity</h2>
          <button
            type="button"
            onClick={() => onNavigate("logs")}
            className="text-[12px] font-medium text-[var(--accent-secondary)] hover:underline cursor-pointer"
          >
            View full log
          </button>
        </div>
        <Card className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-[var(--border)] bg-[var(--bg-secondary)] text-[12px] font-medium text-[var(--text-muted)]">
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Account</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)] text-[13px]">
              {overview.recent_activity.slice(0, 6).map((entry) => (
                <tr key={entry.id} className="hover:bg-[var(--bg-secondary)]/70">
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-[12px] tabular-nums text-[var(--text-muted)]">
                    {formatRelativeTime(entry.timestamp)}
                  </td>
                  <td className="px-4 py-3 text-[var(--text-muted)]">
                    {entry.connection_label || "Gateway"}
                  </td>
                  <td className="px-4 py-3 font-mono text-[12px]">
                    {entry.tool_name || entry.action}
                  </td>
                  <td className="px-4 py-3">
                    <Badge
                      tone={
                        entry.status === "success"
                          ? "success"
                          : entry.status === "blocked"
                            ? "warning"
                            : entry.status === "error"
                              ? "danger"
                              : "info"
                      }
                    >
                      {entry.status}
                    </Badge>
                  </td>
                </tr>
              ))}
              {overview.recent_activity.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-[13px] text-[var(--text-muted)]">
                    No activity recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>
      </section>
    </div>
  );
}
