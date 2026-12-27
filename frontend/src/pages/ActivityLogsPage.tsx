import React, { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Download } from "lucide-react";
import type { ActivityLog, Connection } from "../types";
import { primaryIdentity } from "../types";
import { formatRelativeTime } from "../lib/utils";
import { Button, Card, Input, Select } from "../components/ui/primitives";
import { StatusBadge } from "../components/common/StatusBadge";

export function ActivityLogsPage({
  logs,
  connections = [],
}: {
  logs: ActivityLog[];
  connections?: Connection[];
}) {
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const connMap = useMemo(() => new Map(connections.map((c) => [c.id, c])), [connections]);

  const filtered = logs.filter((entry) => {
    if (statusFilter && entry.status !== statusFilter) return false;
    const q = search.trim().toLowerCase();
    if (!q) return true;
    const c = entry.connection_id ? connMap.get(entry.connection_id) : undefined;
    const email = c ? primaryIdentity(c).toLowerCase() : "";
    return (
      entry.action.toLowerCase().includes(q) ||
      entry.summary.toLowerCase().includes(q) ||
      entry.connection_label.toLowerCase().includes(q) ||
      entry.tool_name.toLowerCase().includes(q) ||
      email.includes(q)
    );
  });

  function exportJson() {
    const blob = new Blob([JSON.stringify(filtered, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "relayvault-activity-logs.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-[var(--border)] pb-4">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em]">Activity Logs</h1>
          <p className="mt-1 text-[13px] text-[var(--text-muted)]">
            Redacted audit trail. Secret credentials are never recorded or displayed.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={exportJson} disabled={filtered.length === 0}>
          <Download className="h-3.5 w-3.5" /> Export JSON
        </Button>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          placeholder="Search tool, action, email, or summary…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="sm:max-w-sm"
        />
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="sm:max-w-[180px]">
          <option value="">All statuses</option>
          <option value="success">success</option>
          <option value="blocked">blocked</option>
          <option value="error">error</option>
          <option value="info">info</option>
        </Select>
      </div>

      <Card className="overflow-x-auto">
        <table className="w-full text-left text-[12px]">
          <thead className="border-b border-[var(--border)] bg-[var(--bg-secondary)] text-[11px] font-medium uppercase tracking-[0.06em] text-[var(--text-muted)]">
            <tr>
              <th className="w-8 px-3 py-2.5" />
              <th className="px-3 py-2.5">Timestamp</th>
              <th className="px-3 py-2.5">Tool / Action</th>
              <th className="px-3 py-2.5">Account Identity</th>
              <th className="px-3 py-2.5">Status</th>
              <th className="px-3 py-2.5">Summary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {filtered.map((entry) => {
              const isOpen = expandedId === entry.id;
              const conn = entry.connection_id ? connMap.get(entry.connection_id) : undefined;
              const account = conn ? primaryIdentity(conn) : entry.connection_label || "—";
              return (
                <React.Fragment key={entry.id}>
                  <tr
                    onClick={() => setExpandedId(isOpen ? null : entry.id)}
                    className="hover:bg-[var(--bg-secondary)]/70 cursor-pointer"
                  >
                    <td className="px-3 py-2.5 text-[var(--text-muted)]">
                      {isOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
                      {formatRelativeTime(entry.timestamp)}
                    </td>
                    <td className="px-3 py-2.5 font-mono font-medium">
                      {entry.tool_name ? `${entry.action} · ${entry.tool_name}` : entry.action}
                    </td>
                    <td className="max-w-[210px] truncate px-3 py-2.5" title={account}>
                      {account}
                    </td>
                    <td className="px-3 py-2.5">
                      <StatusBadge status={entry.status} />
                    </td>
                    <td className="max-w-sm truncate px-3 py-2.5 text-[var(--text-muted)]">{entry.summary}</td>
                  </tr>
                  {isOpen && (
                    <tr className="bg-[var(--bg-secondary)]/50">
                      <td colSpan={6} className="px-6 py-3">
                        <div className="mb-2 flex flex-wrap gap-4 text-[11px] text-[var(--text-muted)]">
                          <span>Actor: <strong className="text-[var(--text)]">{entry.actor}</strong></span>
                          <span>Time (UTC): <code className="font-mono">{entry.timestamp}</code></span>
                          {conn && <span>Provider: <strong className="text-[var(--text)]">{conn.provider_name}</strong></span>}
                        </div>
                        <pre className="overflow-x-auto rounded-[8px] border border-[var(--border)] bg-[var(--bg)] p-2.5 text-[11px] font-mono">
                          {JSON.stringify({ summary: entry.summary, metadata: entry.metadata_json }, null, 2)}
                        </pre>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-[var(--text-muted)]">
                  No log entries match your filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
