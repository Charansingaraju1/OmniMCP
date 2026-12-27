import { useMemo, useState } from "react";
import { Play, ShieldAlert } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { Connection, NavSection, ToolItem } from "../types";
import { primaryIdentity } from "../types";
import { Badge, Button, Card, Input, Textarea } from "../components/ui/primitives";
import { RiskBadge } from "../components/common/StatusBadge";

function defaultArgsForSchema(schema: Record<string, unknown>): string {
  const props = (schema.properties as Record<string, Record<string, unknown>> | undefined) ?? {};
  const sample: Record<string, unknown> = {};
  for (const [k, def] of Object.entries(props)) {
    if (def.default !== undefined) sample[k] = def.default;
    else if (def.type === "string") sample[k] = k === "query" ? "internship" : "example";
    else if (def.type === "integer") sample[k] = 5;
  }
  return JSON.stringify(sample, null, 2);
}

export function ToolsPage({
  tools,
  connections,
  onChanged,
  onNavigate,
}: {
  tools: ToolItem[];
  connections: Connection[];
  onChanged: () => void;
  onNavigate: (section: NavSection) => void;
}) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<ToolItem | null>(tools[0] ?? null);
  const [argsJson, setArgsJson] = useState(() => (tools[0] ? defaultArgsForSchema(tools[0].input_schema) : "{}"));
  const [approvalId, setApprovalId] = useState("");
  const [output, setOutput] = useState<string | null>(null);
  const [approvalPrompt, setApprovalPrompt] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const connMap = useMemo(() => new Map(connections.map((c) => [c.id, c])), [connections]);

  const filtered = tools.filter((t) => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    const acct = connMap.get(t.connection_id);
    const email = acct ? primaryIdentity(acct).toLowerCase() : "";
    return (
      t.namespaced_name.toLowerCase().includes(q) ||
      t.raw_tool_name.toLowerCase().includes(q) ||
      t.description.toLowerCase().includes(q) ||
      email.includes(q)
    );
  });

  function pickTool(tool: ToolItem) {
    setSelected(tool);
    setArgsJson(defaultArgsForSchema(tool.input_schema));
    setApprovalId("");
    setOutput(null);
    setApprovalPrompt(null);
  }

  async function runTool() {
    if (!selected) return;
    setBusy(true);
    setOutput(null);
    setApprovalPrompt(null);
    try {
      const parsed = JSON.parse(argsJson || "{}") as Record<string, unknown>;
      const res = await api.invokeTool({
        connection_id: selected.connection_id,
        tool_name: selected.raw_tool_name,
        arguments: parsed,
        approval_id: approvalId.trim() || undefined,
      });
      setOutput(JSON.stringify(res, null, 2));
      onChanged();
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "approval_required" && typeof err.details.approval_id === "string") {
          setApprovalId(err.details.approval_id);
          setApprovalPrompt(err.message);
        }
        setOutput(JSON.stringify({ error: err.code, message: err.message, details: err.details }, null, 2));
        onChanged();
      } else {
        setOutput(String(err));
      }
    } finally {
      setBusy(false);
    }
  }

  const selConn = selected ? connMap.get(selected.connection_id) : undefined;

  return (
    <div className="space-y-4">
      <div className="border-b border-[var(--border)] pb-4">
        <h1 className="text-[22px] font-semibold tracking-[-0.02em]">Available Tools</h1>
        <p className="mt-1 text-[13px] text-[var(--text-muted)]">
          Inspect schemas and test tools with explicit account routing.
        </p>
      </div>

      <Input
        placeholder="Search by tool name, provider, or account email…"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        className="sm:max-w-sm"
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
        <Card className="divide-y divide-[var(--border)] overflow-hidden lg:col-span-2 max-h-[650px] overflow-y-auto">
          {filtered.map((t) => {
            const c = connMap.get(t.connection_id);
            const email = c ? primaryIdentity(c) : t.account_alias;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => pickTool(t)}
                className={`w-full p-3 text-left transition-colors cursor-pointer ${
                  selected?.id === t.id ? "bg-[var(--accent-soft)]" : "hover:bg-[var(--bg-secondary)]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-[12px] font-medium">{t.namespaced_name}</span>
                  <RiskBadge risk={t.risk_level} />
                </div>
                <div className="mt-1 truncate text-[11px] text-[var(--text-muted)]" title={email}>
                  {email} · {t.provider_id}
                  {t.is_mock ? " · Demo" : ""}
                </div>
              </button>
            );
          })}
          {filtered.length === 0 && (
            <div className="p-6 text-center text-[12px] text-[var(--text-muted)]">No tools match this search.</div>
          )}
        </Card>

        <Card className="p-5 lg:col-span-3 space-y-4">
          {!selected ? (
            <p className="py-12 text-center text-[13px] text-[var(--text-muted)]">Select a tool to inspect and test it.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[var(--border)] pb-3">
                <div>
                  <h2 className="font-mono text-[14px] font-semibold">{selected.namespaced_name}</h2>
                  <p className="mt-1 text-[12px] text-[var(--text-muted)]">{selected.description}</p>
                </div>
                <div className="flex items-center gap-1.5">
                  <RiskBadge risk={selected.risk_level} />
                  {selected.requires_approval && <Badge tone="warning">Approval required</Badge>}
                </div>
              </div>

              <div className="rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] px-3.5 py-2.5 text-[12px]">
                Executes as{" "}
                <strong className="font-semibold text-[var(--text)]">
                  {selConn ? primaryIdentity(selConn) : selected.account_alias}
                </strong>{" "}
                <span className="text-[var(--text-muted)]">({selected.connection_display_name})</span>
              </div>

              <div className="space-y-1">
                <label className="text-[12px] font-medium">Input schema</label>
                <pre className="max-h-36 overflow-auto rounded-[8px] border border-[var(--border)] bg-[var(--bg)] p-2.5 text-[11px] font-mono">
                  {JSON.stringify(selected.input_schema, null, 2)}
                </pre>
              </div>

              <div className="space-y-1">
                <label className="text-[12px] font-medium">Arguments (JSON)</label>
                <Textarea rows={4} value={argsJson} onChange={(e) => setArgsJson(e.target.value)} />
              </div>

              {selected.requires_approval && (
                <div className="space-y-1">
                  <label className="text-[12px] font-medium">Approval ID (after human approval in Permissions)</label>
                  <Input placeholder="apr_..." value={approvalId} onChange={(e) => setApprovalId(e.target.value)} />
                </div>
              )}

              {approvalPrompt && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--warning)]/35 bg-[var(--warning-bg)] p-3 text-[12px] text-[var(--warning)]">
                  <span className="flex items-center gap-1.5">
                    <ShieldAlert className="h-4 w-4 shrink-0" /> Blocked until approved by you.
                  </span>
                  <Button variant="secondary" size="sm" onClick={() => onNavigate("permissions")}>
                    Open Permissions
                  </Button>
                </div>
              )}

              <Button variant="primary" size="sm" onClick={() => void runTool()} disabled={busy}>
                <Play className="h-3.5 w-3.5" /> {busy ? "Running…" : "Test tool"}
              </Button>

              {output && (
                <div className="space-y-1">
                  <label className="text-[12px] font-medium">Result</label>
                  <pre className="max-h-72 overflow-auto rounded-[8px] border border-[var(--border)] bg-[var(--bg)] p-3 text-[11px] font-mono">
                    {output}
                  </pre>
                </div>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
