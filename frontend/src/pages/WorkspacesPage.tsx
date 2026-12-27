import React, { useState } from "react";
import { FolderPlus, Trash2 } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { Connection, ToolItem, Workspace } from "../types";
import { Badge, Button, Card, Input, Select } from "../components/ui/primitives";

export function WorkspacesPage({
  workspaces,
  connections,
  tools,
  onChanged,
}: {
  workspaces: Workspace[];
  connections: Connection[];
  tools: ToolItem[];
  onChanged: () => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [writePolicy, setWritePolicy] = useState<"read_only" | "approval_required">("approval_required");
  const [selectedWs, setSelectedWs] = useState<string>(workspaces[0]?.id ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  React.useEffect(() => {
    if (!selectedWs && workspaces[0]?.id) setSelectedWs(workspaces[0].id);
  }, [workspaces, selectedWs]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const ws = await api.createWorkspace({ name, description, color: "indigo", default_write_policy: writePolicy });
      setName("");
      setDescription("");
      setSelectedWs(ws.id);
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create workspace.");
    } finally {
      setBusy(false);
    }
  }

  async function handleMoveConnection(connId: string, newWorkspaceId: string) {
    setError(null);
    try {
      await api.updateConnection(connId, { workspace_id: newWorkspaceId });
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to move connection.");
    }
  }

  async function handleRename(ws: Workspace) {
    const next = window.prompt("Rename workspace:", ws.name);
    if (!next || next.trim() === ws.name) return;
    try {
      await api.updateWorkspace(ws.id, { name: next.trim() });
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to rename workspace.");
    }
  }

  async function handlePolicyToggle(ws: Workspace) {
    const next = ws.default_write_policy === "read_only" ? "approval_required" : "read_only";
    try {
      await api.updateWorkspace(ws.id, { default_write_policy: next });
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update policy.");
    }
  }

  const wsTools = tools.filter((t) => !selectedWs || t.workspace_id === selectedWs);

  return (
    <div className="space-y-6">
      <div className="border-b border-[var(--border)] pb-4">
        <h1 className="text-[24px] font-semibold leading-8 tracking-[-0.4px]">Workspaces</h1>
        <p className="mt-1 text-[13px] text-[var(--text-muted)]">
          Group accounts by identity with separate permission policies.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-300">
          {error}
        </div>
      )}

      <Card className="p-4">
        <h2 className="mb-3 text-sm font-semibold">Create Workspace</h2>
        <form onSubmit={handleCreate} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <Input required placeholder="Workspace name" value={name} onChange={(e) => setName(e.target.value)} />
          <Input placeholder="Short description" value={description} onChange={(e) => setDescription(e.target.value)} />
          <Select
            value={writePolicy}
            onChange={(e) => setWritePolicy(e.target.value as "read_only" | "approval_required")}
          >
            <option value="approval_required">Write: Approval required</option>
            <option value="read_only">Write: Strictly blocked</option>
          </Select>
          <Button type="submit" variant="primary" disabled={busy}>
            <FolderPlus className="h-3.5 w-3.5" /> Create
          </Button>
        </form>
      </Card>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {workspaces.map((ws) => {
          const wsConns = connections.filter((c) => c.workspace_id === ws.id);
          return (
            <Card key={ws.id} className="p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold">{ws.name}</h3>
                  <p className="text-xs text-[var(--text-muted)]">{ws.description || "No description"}</p>
                </div>
                <Badge tone={ws.default_write_policy === "read_only" ? "warning" : "info"}>
                  {ws.default_write_policy === "read_only" ? "Read-only policy" : "Approval policy"}
                </Badge>
              </div>
              <div className="flex flex-wrap gap-2 text-[11px] text-[var(--text-muted)]">
                <span>{ws.connection_count} connections</span>
                <span>·</span>
                <span>{ws.tool_count} tools</span>
              </div>
              <div className="flex flex-wrap gap-1.5 border-t border-[var(--border)] pt-2.5">
                <Button variant="secondary" size="sm" onClick={() => void handleRename(ws)}>
                  Rename
                </Button>
                <Button variant="secondary" size="sm" onClick={() => void handlePolicyToggle(ws)}>
                  Toggle Policy
                </Button>
                <Button variant="outline" size="sm" onClick={() => setSelectedWs(ws.id)}>
                  Filter Tools ({ws.tool_count})
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  className="ml-auto"
                  disabled={wsConns.length > 0}
                  title={wsConns.length > 0 ? "Move connections out before deleting" : "Delete workspace"}
                  onClick={() => {
                    void api
                      .deleteWorkspace(ws.id)
                      .then(onChanged)
                      .catch((e) => setError(e instanceof ApiError ? e.message : "Delete failed."));
                  }}
                >
                  <Trash2 className="h-3 w-3" />
                </Button>
              </div>
            </Card>
          );
        })}
      </div>

      <Card className="p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Move Connections Between Workspaces</h2>
        </div>
        <div className="divide-y divide-[var(--border)]">
          {connections.map((c) => (
            <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-xs">
              <div>
                <span className="font-medium">{c.display_name}</span>{" "}
                <span className="text-[var(--text-muted)]">({c.account_alias})</span>
              </div>
              <Select
                aria-label={`Workspace for ${c.display_name}`}
                value={c.workspace_id}
                onChange={(e) => void handleMoveConnection(c.id, e.target.value)}
                className="w-48 py-1 text-xs"
              >
                {workspaces.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </Select>
            </div>
          ))}
        </div>
      </Card>

      <Card className="p-4 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Tools Filtered by Workspace</h2>
          <Select value={selectedWs} onChange={(e) => setSelectedWs(e.target.value)} className="w-48 py-1 text-xs">
            <option value="">All workspaces</option>
            {workspaces.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex flex-wrap gap-1.5 pt-1">
          {wsTools.length === 0 ? (
            <span className="text-xs text-[var(--text-muted)]">No tools in this workspace.</span>
          ) : (
            wsTools.map((t) => (
              <Badge key={t.id} tone="neutral" className="font-mono">
                {t.namespaced_name}
              </Badge>
            ))
          )}
        </div>
      </Card>
    </div>
  );
}
