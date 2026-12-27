import { Info } from "lucide-react";
import type { UsageSummary } from "../types";
import { formatRelativeTime } from "../lib/utils";
import { Card } from "../components/ui/primitives";
import { StatusBadge } from "../components/common/StatusBadge";

export function UsagePage({ usage }: { usage: UsageSummary | null }) {
  if (!usage) {
    return <div className="py-12 text-center text-[13px] text-[var(--text-muted)]">Loading usage telemetry…</div>;
  }

  return (
    <div className="space-y-6">
      <div className="border-b border-[var(--border)] pb-4">
        <h1 className="text-[22px] font-semibold tracking-[-0.02em]">Usage</h1>
        <p className="mt-1 text-[13px] text-[var(--text-muted)]">
          Measured tool requests, outcomes, latency, and provider usage recorded locally.
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)] px-4 py-3 text-[12px] text-[var(--text-secondary)]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--text-muted)]" />
        <span>
          Third-party services (Gmail, Google Drive, GitHub, Zapier, Notion, Slack) enforce their own API quotas, rate limits, and plan restrictions. None are unlimited or guaranteed permanently free.
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-[12px] text-[var(--text-muted)]">Tool requests</div>
          <div className="mt-1 text-[26px] font-semibold tabular-nums">{usage.total_calls}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[12px] text-[var(--text-muted)]">Succeeded</div>
          <div className="mt-1 text-[26px] font-semibold tabular-nums text-[var(--healthy)]">{usage.ok_calls}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[12px] text-[var(--text-muted)]">Failed / Blocked</div>
          <div className="mt-1 text-[26px] font-semibold tabular-nums text-[var(--warning)]">
            {usage.error_calls + usage.blocked_calls}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-[12px] text-[var(--text-muted)]">Avg duration</div>
          <div className="mt-1 text-[26px] font-semibold tabular-nums">{usage.avg_duration_ms} ms</div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card className="p-5 space-y-3">
          <h2 className="text-[15px] font-semibold">Provider usage</h2>
          {usage.by_provider.length === 0 ? (
            <p className="py-4 text-[12px] text-[var(--text-muted)]">No provider usage recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {usage.by_provider.map((row) => (
                <div key={row.provider_id} className="space-y-1 text-[12px]">
                  <div className="flex justify-between">
                    <span className="font-medium">{row.label}</span>
                    <span className="font-mono tabular-nums text-[var(--text-muted)]">
                      {row.calls} {row.calls === 1 ? "call" : "calls"}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-[var(--surface-muted)] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[var(--accent)]"
                      style={{ width: `${Math.max(5, Math.round((row.calls / Math.max(1, usage.total_calls)) * 100))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-[15px] font-semibold">Usage by account</h2>
          {usage.by_connection.length === 0 ? (
            <p className="py-4 text-[12px] text-[var(--text-muted)]">No calls recorded yet.</p>
          ) : (
            <div className="divide-y divide-[var(--border)]">
              {usage.by_connection.map((row) => (
                <div key={row.connection_id} className="flex items-center justify-between py-2 text-[12px]">
                  <span className="truncate font-medium">{row.label}</span>
                  <span className="font-mono tabular-nums text-[var(--text-muted)]">
                    {row.calls} {row.calls === 1 ? "call" : "calls"} · {row.avg_duration_ms} ms
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card className="overflow-x-auto">
        <div className="border-b border-[var(--border)] px-4 py-3 text-[14px] font-semibold">Recent invocations</div>
        <table className="w-full text-left text-[12px]">
          <thead className="bg-[var(--bg-secondary)] text-[11px] uppercase tracking-[0.05em] text-[var(--text-muted)]">
            <tr>
              <th className="px-4 py-2">Time</th>
              <th className="px-4 py-2">Account</th>
              <th className="px-4 py-2">Tool</th>
              <th className="px-4 py-2">Status</th>
              <th className="px-4 py-2 text-right">Duration</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {usage.recent_calls.map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-2 text-[var(--text-muted)]">{formatRelativeTime(r.timestamp)}</td>
                <td className="px-4 py-2">{r.connection_label}</td>
                <td className="px-4 py-2 font-mono">{r.tool_name}</td>
                <td className="px-4 py-2">
                  <StatusBadge status={r.status} />
                </td>
                <td className="px-4 py-2 text-right font-mono tabular-nums">{r.duration_ms} ms</td>
              </tr>
            ))}
            {usage.recent_calls.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-[var(--text-muted)]">
                  Invoke tools from Available Tools or any connected MCP client to populate usage telemetry.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
