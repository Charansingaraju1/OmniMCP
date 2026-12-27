import { useMemo } from "react";
import { AlertTriangle, Check, ShieldCheck, X } from "lucide-react";
import { api } from "../lib/api";
import { formatRelativeTime } from "../lib/utils";
import type { ApprovalRequest, Connection } from "../types";
import { primaryIdentity } from "../types";
import { Badge, Button, Card } from "../components/ui/primitives";
import { RiskBadge, StatusBadge } from "../components/common/StatusBadge";

export function PermissionsPage({
  approvals,
  connections,
  onChanged,
}: {
  approvals: ApprovalRequest[];
  connections: Connection[];
  onChanged: () => void;
}) {
  const connMap = useMemo(() => new Map(connections.map((c) => [c.id, c])), [connections]);

  async function decide(id: string, decision: "approved" | "denied") {
    await api.decideApproval(id, decision);
    onChanged();
  }

  async function togglePermissionMode(conn: Connection) {
    const next = conn.permission_mode === "read_only" ? "approval_required" : "read_only";
    await api.updateConnection(conn.id, { permission_mode: next });
    onChanged();
  }

  async function toggleEnabled(conn: Connection) {
    await api.updateConnection(conn.id, { enabled: !conn.enabled });
    onChanged();
  }

  const pending = approvals.filter((a) => a.status === "pending");
  const history = approvals.filter((a) => a.status !== "pending");

  return (
    <div className="space-y-6">
      <div className="border-b border-[var(--border)] pb-4">
        <h1 className="text-[22px] font-semibold tracking-[-0.02em]">Permissions</h1>
        <p className="mt-1 text-[13px] text-[var(--text-muted)]">
          Control read-only, write, and disabled access per account. Sensitive actions always require human approval.
        </p>
      </div>

      {/* Distinct sensitive-action approval queue */}
      <Card className="p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[15px] font-semibold">Sensitive actions awaiting approval ({pending.length})</h2>
          <Badge tone={pending.length > 0 ? "warning" : "success"}>
            <ShieldCheck className="h-3 w-3" /> Single-use &amp; parameter-bound
          </Badge>
        </div>

        {pending.length === 0 ? (
          <p className="py-6 text-center text-[12px] text-[var(--text-muted)]">
            No pending approvals. Read-only operations execute directly when authorized.
          </p>
        ) : (
          <div className="space-y-3">
            {pending.map((req) => (
              <div
                key={req.id}
                className="rounded-[10px] border-2 border-dashed border-[var(--warning)]/60 bg-[var(--warning-bg)] p-4 space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 text-[13px] font-semibold text-[var(--warning)]">
                      <AlertTriangle className="h-4 w-4 shrink-0" />
                      <span>Human approval required</span>
                      <RiskBadge risk={req.risk_level} />
                    </div>
                    <div className="mt-1 text-[12px] text-[var(--text)]">
                      Tool <code className="font-mono font-semibold">{req.tool_name}</code> on{" "}
                      <strong>{req.connection_label}</strong>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button variant="danger" size="sm" onClick={() => void decide(req.id, "denied")}>
                      <X className="h-3.5 w-3.5" /> Deny Action
                    </Button>
                    <Button variant="primary" size="sm" onClick={() => void decide(req.id, "approved")}>
                      <Check className="h-3.5 w-3.5" /> Approve Once
                    </Button>
                  </div>
                </div>
                <pre className="overflow-x-auto rounded-[8px] border border-[var(--border)] bg-[var(--surface)] p-3 text-[11px] font-mono">
                  {JSON.stringify(req.redacted_params, null, 2)}
                </pre>
                <div className="flex flex-wrap justify-between gap-2 font-mono text-[10px] text-[var(--text-muted)]">
                  <span>hash: {req.params_hash}</span>
                  <span>Expires {formatRelativeTime(req.expires_at)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Account & Application Permission Table */}
      <Card className="p-5 space-y-3">
        <h2 className="text-[15px] font-semibold">Account &amp; application access</h2>
        <div className="divide-y divide-[var(--border)]">
          {connections.map((c) => {
            const email = primaryIdentity(connMap.get(c.id) ?? c);
            return (
              <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-[13px]">
                <div className="min-w-0">
                  <div className="truncate font-medium" title={email}>{email}</div>
                  <div className="truncate text-[12px] text-[var(--text-muted)]">{c.display_name}</div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={!c.enabled ? "neutral" : c.permission_mode === "read_only" ? "success" : "warning"}>
                    {!c.enabled ? "Disabled" : c.permission_mode === "read_only" ? "Read-only" : "Write w/ approval"}
                  </Badge>
                  <Button variant="outline" size="sm" disabled={!c.enabled} onClick={() => void togglePermissionMode(c)}>
                    {c.permission_mode === "read_only" ? "Allow writes" : "Set read-only"}
                  </Button>
                  <Button variant={c.enabled ? "danger" : "secondary"} size="sm" onClick={() => void toggleEnabled(c)}>
                    {c.enabled ? "Disable" : "Enable"}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {history.length > 0 && (
        <Card className="p-5 space-y-2">
          <h2 className="text-[15px] font-semibold">Approval history</h2>
          <div className="divide-y divide-[var(--border)]">
            {history.map((req) => (
              <div key={req.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-[12px]">
                <div>
                  <span className="font-mono font-medium">{req.tool_name}</span> · {req.connection_label}
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={req.status} />
                  <span className="text-[11px] text-[var(--text-muted)]">{formatRelativeTime(req.created_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
