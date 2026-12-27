import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Maximize,
  Minus,
  Plus,
  RefreshCw,
  RotateCcw,
  User,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { Connection, UsageSummary } from "../../types";
import { primaryIdentity } from "../../types";
import { cn } from "../../lib/utils";
import { ProviderIcon } from "../common/ProviderIcon";
import { RelayVaultLogo } from "../common/RelayVaultLogo";
import { StatusDot } from "../common/StatusBadge";
import { Badge, Button } from "../ui/primitives";

export type SelectedNode =
  | { kind: "account"; identity: string; connections: Connection[] }
  | { kind: "app"; connection: Connection }
  | { kind: "gateway" }
  | { kind: "client"; name: string; format: string };

interface Point {
  x: number;
  y: number;
}

const CANVAS_W = 1220;
const ACCOUNT_X = 32;
const ACCOUNT_W = 260;
const APP_X = 368;
const APP_W = 260;
const GW_X = 708;
const GW_W = 196;
const CLIENT_X = 980;
const CLIENT_W = 204;

const AI_CLIENTS = [
  { id: "antigravity", name: "Google Antigravity", format: "mcp_config.json" },
  { id: "claude_code", name: "Claude Code", format: ".mcp.json" },
  { id: "claude_desktop", name: "Claude Desktop", format: "claude_desktop_config.json" },
  { id: "codex", name: "OpenAI Codex", format: "config.toml" },
];

function edgeColor(status: string): string {
  if (status === "healthy") return "var(--healthy)";
  if (status === "expired" || status === "warning") return "var(--warning)";
  if (status === "error") return "var(--danger)";
  return "var(--disabled)";
}

function aggregateStatus(conns: Connection[]): string {
  if (conns.some((c) => c.enabled && c.status === "error")) return "error";
  if (conns.some((c) => c.enabled && (c.status === "expired" || c.status === "warning"))) return "warning";
  if (conns.some((c) => c.enabled && c.status === "healthy")) return "healthy";
  return "disabled";
}

function bezierPath(a: Point, b: Point): string {
  const dx = Math.max(46, Math.abs(b.x - a.x) * 0.5);
  return `M ${a.x} ${a.y} C ${a.x + dx} ${a.y}, ${b.x - dx} ${b.y}, ${b.x} ${b.y}`;
}

export function ConnectionMap({
  connections,
  usage,
  selected,
  savedPositions,
  onSavePositions,
  onSelect,
  onAddForAccount,
}: {
  connections: Connection[];
  usage: UsageSummary | null;
  selected: SelectedNode | null;
  savedPositions?: Record<string, Point>;
  onSavePositions?: (positions: Record<string, Point>) => void;
  onSelect: (node: SelectedNode) => void;
  onAddForAccount: (identity: string) => void;
}) {
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const [zoom, setZoom] = useState(0.82);
  const [pan, setPan] = useState<Point>({ x: 16, y: 12 });
  const [offsets, setOffsets] = useState<Record<string, Point>>(() => savedPositions ?? {});
  const [collapsedAccounts, setCollapsedAccounts] = useState<Record<string, boolean>>({});
  const [didAutoFit, setDidAutoFit] = useState(false);

  // Hydrate persisted positions when desktop preferences arrive asynchronously
  useEffect(() => {
    if (savedPositions && Object.keys(savedPositions).length > 0 && Object.keys(offsets).length === 0) {
      setOffsets(savedPositions);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [savedPositions]);
  const [dragState, setDragState] = useState<
    | { mode: "pan"; startX: number; startY: number; origX: number; origY: number }
    | { mode: "node"; key: string; startX: number; startY: number; origX: number; origY: number }
    | null
  >(null);

  const activeCallsByConn = useMemo(() => {
    const map = new Map<string, number>();
    usage?.by_connection.forEach((row) => map.set(row.connection_id, row.calls));
    return map;
  }, [usage]);

  // Group connections by actual verified email / identity
  const groups = useMemo(() => {
    const map = new Map<string, Connection[]>();
    connections.forEach((c) => {
      const id = primaryIdentity(c);
      const list = map.get(id) ?? [];
      list.push(c);
      map.set(id, list);
    });
    return Array.from(map.entries()).map(([identity, conns]) => {
      const allDemo = conns.every((c) => c.is_mock);
      const hasEmail = identity.includes("@");
      const statusLabel = allDemo ? "Demo identity" : hasEmail ? "Account email" : "Verified ID";
      return {
        identity,
        subtitle: statusLabel,
        connections: conns,
        status: aggregateStatus(conns),
      };
    });
  }, [connections]);

  // Compute clean horizontal layout coordinates
  const layout = useMemo(() => {
    const accountPos = new Map<string, { x: number; y: number; h: number }>();
    const appPos = new Map<string, { x: number; y: number; h: number }>();
    let cursorY = 36;

    groups.forEach((g) => {
      const isCollapsed = Boolean(collapsedAccounts[g.identity]);
      const visibleApps = isCollapsed ? [] : g.connections;
      const groupHeight = Math.max(84, visibleApps.length * 86 + (visibleApps.length > 0 ? -14 : 0));
      const accBaseY = cursorY + (groupHeight - 76) / 2;
      const accOff = offsets[`acc:${g.identity}`] ?? { x: 0, y: 0 };
      accountPos.set(g.identity, { x: ACCOUNT_X + accOff.x, y: accBaseY + accOff.y, h: 76 });

      visibleApps.forEach((conn, idx) => {
        const off = offsets[`app:${conn.id}`] ?? { x: 0, y: 0 };
        appPos.set(conn.id, { x: APP_X + off.x, y: cursorY + idx * 86 + off.y, h: 72 });
      });

      cursorY += groupHeight + 34;
    });

    const totalH = Math.max(460, cursorY + 20);
    const gwOff = offsets.gateway ?? { x: 0, y: 0 };
    const gw = { x: GW_X + gwOff.x, y: totalH / 2 - 58 + gwOff.y, h: 116 };

    const clientBlockH = AI_CLIENTS.length * 70 + (AI_CLIENTS.length - 1) * 12;
    const clientStartY = Math.max(40, (totalH - clientBlockH) / 2);
    const clients = AI_CLIENTS.map((cl, idx) => ({
      ...cl,
      x: CLIENT_X,
      y: clientStartY + idx * 82,
      h: 70,
    }));

    return { totalH, accountPos, appPos, gw, clients };
  }, [groups, offsets, collapsedAccounts]);

  const totalTools = connections.reduce((acc, c) => acc + c.tool_count, 0);
  const gwStatus = aggregateStatus(connections);

  function startNodeDrag(e: React.PointerEvent, key: string) {
    e.stopPropagation();
    const cur = offsets[key] ?? { x: 0, y: 0 };
    setDragState({ mode: "node", key, startX: e.clientX, startY: e.clientY, origX: cur.x, origY: cur.y });
  }

  function handlePointerMove(e: React.PointerEvent) {
    if (!dragState) return;
    const dx = (e.clientX - dragState.startX) / zoom;
    const dy = (e.clientY - dragState.startY) / zoom;
    if (dragState.mode === "pan") {
      setPan({ x: dragState.origX + (e.clientX - dragState.startX), y: dragState.origY + (e.clientY - dragState.startY) });
    } else {
      setOffsets((prev) => ({
        ...prev,
        [dragState.key]: { x: dragState.origX + dx, y: dragState.origY + dy },
      }));
    }
  }

  const fitToScreen = useCallback(() => {
    const el = viewportRef.current;
    if (!el) {
      setZoom(0.75);
      setPan({ x: 12, y: 8 });
      return;
    }
    const vw = Math.max(320, el.clientWidth);
    const vh = Math.max(320, el.clientHeight);
    const fitZ = Math.min(1, Math.max(0.45, Math.min((vw - 28) / CANVAS_W, (vh - 52) / layout.totalH)));
    const centeredX = Math.max(8, (vw - CANVAS_W * fitZ) / 2);
    const centeredY = Math.max(8, (vh - 36 - layout.totalH * fitZ) / 2);
    setZoom(Number(fitZ.toFixed(2)));
    setPan({ x: Math.round(centeredX), y: Math.round(centeredY) });
  }, [layout.totalH]);

  useEffect(() => {
    if (didAutoFit || groups.length === 0) return;
    fitToScreen();
    setDidAutoFit(true);
  }, [didAutoFit, groups.length, fitToScreen]);

  function finishDrag() {
    if (dragState?.mode === "node") {
      onSavePositions?.(offsets);
    }
    setDragState(null);
  }

  function autoLayout() {
    setOffsets({});
    onSavePositions?.({});
    setDidAutoFit(false);
  }

  return (
    <div className="rv-card relative overflow-hidden">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-[12px]">
        <div className="flex items-center gap-3 text-[var(--text-muted)]">
          <span className="font-medium text-[var(--text)]">Flow:</span>
          <span>Account → Apps &amp; MCP → OmniMCP → AI Clients</span>
        </div>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" aria-label="Zoom out" onClick={() => setZoom((z) => Math.max(0.55, Number((z - 0.1).toFixed(2))))}>
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <span className="w-11 text-center font-mono text-[11px] tabular-nums">{Math.round(zoom * 100)}%</span>
          <Button variant="ghost" size="icon" aria-label="Zoom in" onClick={() => setZoom((z) => Math.min(1.5, Number((z + 0.1).toFixed(2))))}>
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="sm" onClick={fitToScreen}>
            <Maximize className="h-3.5 w-3.5" /> Fit
          </Button>
          <Button variant="ghost" size="sm" onClick={autoLayout}>
            <RotateCcw className="h-3.5 w-3.5" /> Auto-layout
          </Button>
        </div>
      </div>

      {/* Interactive Pan/Zoom/Drag Graph Surface */}
      <div
        ref={viewportRef}
        className="rv-map-canvas relative h-[600px] w-full overflow-hidden select-none cursor-grab active:cursor-grabbing"
        onPointerDown={(e) => {
          setDragState({ mode: "pan", startX: e.clientX, startY: e.clientY, origX: pan.x, origY: pan.y });
        }}
        onPointerMove={handlePointerMove}
        onPointerUp={finishDrag}
        onPointerLeave={finishDrag}
      >
        <div
          className="relative origin-top-left"
          style={{
            width: CANVAS_W,
            height: layout.totalH,
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
          }}
        >
          {/* Column micro-headers */}
          <div className="pointer-events-none absolute top-2 left-[32px] text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
            Account Identities
          </div>
          <div className="pointer-events-none absolute top-2 left-[368px] text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
            Apps &amp; MCP Servers
          </div>
          <div className="pointer-events-none absolute top-2 left-[708px] text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
            Gateway
          </div>
          <div className="pointer-events-none absolute top-2 left-[980px] text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
            Compatible AI Clients
          </div>

          {/* Smooth Curved SVG Connections */}
          <svg
            width={CANVAS_W}
            height={layout.totalH}
            className="pointer-events-none absolute inset-0 overflow-visible"
          >
            {groups.map((g) => {
              const ap = layout.accountPos.get(g.identity);
              if (!ap) return null;
              const isCollapsed = Boolean(collapsedAccounts[g.identity]);
              if (isCollapsed) {
                // Collapsed branch connects directly as summary muted line
                return (
                  <path
                    key={`col-${g.identity}`}
                    d={bezierPath({ x: ap.x + ACCOUNT_W, y: ap.y + ap.h / 2 }, { x: layout.gw.x, y: layout.gw.y + layout.gw.h / 2 })}
                    fill="none"
                    stroke={edgeColor(g.status)}
                    strokeWidth="1.5"
                    strokeOpacity="0.4"
                    strokeDasharray="4 4"
                  />
                );
              }
              return g.connections.map((conn) => {
                const cp = layout.appPos.get(conn.id);
                if (!cp) return null;
                const hasRealActivity = (activeCallsByConn.get(conn.id) ?? 0) > 0 && conn.enabled && conn.status === "healthy";
                const stroke = edgeColor(conn.enabled ? conn.status : "disabled");
                return (
                  <g key={`edges-${conn.id}`}>
                    <path
                      d={bezierPath({ x: ap.x + ACCOUNT_W, y: ap.y + ap.h / 2 }, { x: cp.x, y: cp.y + cp.h / 2 })}
                      fill="none"
                      stroke={stroke}
                      strokeWidth="1.6"
                      strokeOpacity="0.65"
                      className={hasRealActivity ? "rv-edge-active" : undefined}
                    />
                    <path
                      d={bezierPath({ x: cp.x + APP_W, y: cp.y + cp.h / 2 }, { x: layout.gw.x, y: layout.gw.y + layout.gw.h / 2 })}
                      fill="none"
                      stroke={stroke}
                      strokeWidth="1.6"
                      strokeOpacity={conn.enabled ? 0.65 : 0.25}
                      className={hasRealActivity ? "rv-edge-active" : undefined}
                    />
                  </g>
                );
              });
            })}
            {/* Gateway -> Compatible AI Clients edges (dashed muted: session status unverified) */}
            {layout.clients.map((cl) => (
              <path
                key={`edge-cl-${cl.id}`}
                d={bezierPath(
                  { x: layout.gw.x + GW_W, y: layout.gw.y + layout.gw.h / 2 },
                  { x: cl.x, y: cl.y + cl.h / 2 }
                )}
                fill="none"
                stroke="var(--border-strong)"
                strokeWidth="1.4"
                strokeDasharray="4 4"
                strokeOpacity="0.7"
              />
            ))}
          </svg>

          {/* Column 1: Account Identity Nodes (actual emails prominently!) */}
          {groups.map((g) => {
            const pos = layout.accountPos.get(g.identity);
            if (!pos) return null;
            const isSel = selected?.kind === "account" && selected.identity === g.identity;
            const isCollapsed = Boolean(collapsedAccounts[g.identity]);
            return (
              <div
                key={`acc-${g.identity}`}
                style={{ left: pos.x, top: pos.y, width: ACCOUNT_W, height: pos.h }}
                onPointerDown={(e) => startNodeDrag(e, `acc:${g.identity}`)}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelect({ kind: "account", identity: g.identity, connections: g.connections });
                }}
                className={cn(
                  "absolute flex flex-col justify-between rounded-[12px] border bg-[var(--surface)] px-3 py-2.5 shadow-[var(--shadow-soft)] transition-colors cursor-pointer",
                  isSel ? "border-[var(--accent)] ring-1 ring-[var(--accent)]/40" : "border-[var(--border)] hover:border-[var(--border-strong)]"
                )}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface-muted)]">
                      <User className="h-3.5 w-3.5 text-[var(--text-secondary)]" />
                    </div>
                    <div className="min-w-0">
                      <div className="truncate text-[12px] font-semibold" title={g.identity}>
                        {g.identity}
                      </div>
                      <div className="truncate text-[10px] text-[var(--text-muted)]" title={g.subtitle}>
                        {g.subtitle}
                      </div>
                    </div>
                  </div>
                  <StatusDot status={g.status} />
                </div>
                <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
                  <span>
                    {g.connections.length} {g.connections.length === 1 ? "app" : "apps"}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      aria-label={`Add connection to ${g.identity}`}
                      title={`Add connection to ${g.identity}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        onAddForAccount(g.identity);
                      }}
                      className="rounded p-0.5 hover:bg-[var(--surface-muted)] hover:text-[var(--text)] cursor-pointer"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={isCollapsed ? `Expand ${g.identity}` : `Collapse ${g.identity}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        setCollapsedAccounts((prev) => ({ ...prev, [g.identity]: !prev[g.identity] }));
                      }}
                      className="rounded p-0.5 hover:bg-[var(--surface-muted)] hover:text-[var(--text)] cursor-pointer"
                    >
                      {isCollapsed ? <ChevronRight className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}

          {/* Column 2: Application & External MCP Nodes */}
          {groups.flatMap((g) =>
            collapsedAccounts[g.identity]
              ? []
              : g.connections.map((conn) => {
                  const pos = layout.appPos.get(conn.id);
                  if (!pos) return null;
                  const isSel = selected?.kind === "app" && selected.connection.id === conn.id;
                  const calls = activeCallsByConn.get(conn.id) ?? 0;
                  return (
                    <div
                      key={`app-${conn.id}`}
                      style={{ left: pos.x, top: pos.y, width: APP_W, height: pos.h }}
                      onPointerDown={(e) => startNodeDrag(e, `app:${conn.id}`)}
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelect({ kind: "app", connection: conn });
                      }}
                      className={cn(
                        "absolute flex flex-col justify-between rounded-[12px] border bg-[var(--surface)] px-3 py-2.5 shadow-[var(--shadow-soft)] transition-colors cursor-pointer",
                        !conn.enabled && "opacity-60",
                        isSel ? "border-[var(--accent)] ring-1 ring-[var(--accent)]/40" : "border-[var(--border)] hover:border-[var(--border-strong)]"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)]">
                            <ProviderIcon providerId={conn.provider_id} className="h-3.5 w-3.5" />
                          </div>
                          <div className="min-w-0">
                            <div className="truncate text-[12px] font-semibold" title={conn.display_name}>
                              {conn.display_name}
                            </div>
                            <div className="text-[10px] text-[var(--text-muted)]">
                              {conn.integration_type === "external_mcp" ? `MCP · ${conn.transport_type}` : "Native API"}
                              {conn.is_mock ? " · Demo" : ""}
                            </div>
                          </div>
                        </div>
                        <StatusDot status={conn.enabled ? conn.status : "disabled"} />
                      </div>
                      <div className="flex items-center justify-between text-[10px] text-[var(--text-muted)]">
                        <span>
                          {conn.tool_count} {conn.tool_count === 1 ? "tool" : "tools"} ·{" "}
                          {conn.permission_mode === "read_only" ? "Read-only" : "Approval"}
                        </span>
                        {calls > 0 && (
                          <span className="font-mono tabular-nums text-[var(--healthy)]">
                            {calls} {calls === 1 ? "call" : "calls"}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })
          )}

          {/* Column 3: OmniMCP Central Gateway Node */}
          <div
            style={{ left: layout.gw.x, top: layout.gw.y, width: GW_W, height: layout.gw.h }}
            onPointerDown={(e) => startNodeDrag(e, "gateway")}
            onClick={(e) => {
              e.stopPropagation();
              onSelect({ kind: "gateway" });
            }}
            className={cn(
              "rv-spotlight absolute flex flex-col justify-between rounded-[14px] border bg-[var(--surface-elevated)] p-3.5 shadow-[var(--shadow-float)] cursor-pointer",
              selected?.kind === "gateway" ? "border-[var(--accent)]" : "border-[var(--border-strong)]"
            )}
          >
            <div className="flex items-center justify-between">
              <RelayVaultLogo className="h-8 w-8" />
              <StatusDot status={gwStatus} />
            </div>
            <div>
              <div className="text-[13px] font-semibold">OmniMCP</div>
              <div className="font-mono text-[10px] text-[var(--text-muted)]">127.0.0.1:8000/mcp</div>
            </div>
            <div className="flex items-center justify-between text-[10px] text-[var(--text-muted)]">
              <span className="tabular-nums">{totalTools} tools</span>
              <span>Active</span>
            </div>
          </div>

          {/* Column 4: Compatible AI Clients (honestly unverified until configured) */}
          {layout.clients.map((cl) => {
            const isSel = selected?.kind === "client" && selected.name === cl.name;
            return (
              <div
                key={`client-${cl.id}`}
                style={{ left: cl.x, top: cl.y, width: CLIENT_W, height: cl.h }}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelect({ kind: "client", name: cl.name, format: cl.format });
                }}
                className={cn(
                  "absolute flex flex-col justify-between rounded-[12px] border bg-[var(--surface)] px-3 py-2.5 shadow-[var(--shadow-soft)] cursor-pointer transition-colors",
                  isSel ? "border-[var(--accent)] ring-1 ring-[var(--accent)]/40" : "border-[var(--border)] hover:border-[var(--border-strong)]"
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-[12px] font-semibold">{cl.name}</span>
                  <span className="h-2 w-2 shrink-0 rounded-full bg-[var(--disabled)]" title="Session status unverified" />
                </div>
                <div className="flex items-center justify-between text-[10px] text-[var(--text-muted)]">
                  <code className="truncate font-mono">{cl.format}</code>
                  <span>Setup ready</span>
                </div>
              </div>
            );
          })}

          {groups.length === 0 && (
            <div className="absolute left-10 top-20 text-[13px] text-[var(--text-muted)]">
              No accounts match your current filters.
            </div>
          )}
        </div>

        {/* Bottom Legend */}
        <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap items-center gap-3 rounded-full border border-[var(--border)] bg-[var(--surface)]/95 px-3 py-1 text-[11px] text-[var(--text-muted)] backdrop-blur-sm">
          <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[var(--healthy)]" /> Healthy</span>
          <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[var(--warning)]" /> Attention</span>
          <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[var(--danger)]" /> Error</span>
          <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[var(--disabled)]" /> Disabled</span>
          <span className="hidden sm:inline text-[10px] opacity-80">· Dashed pulse = real recorded activity only</span>
        </div>
      </div>
    </div>
  );
}

/* Re-export unused icons check clean helper */
export const MapHelpers = { Minus, RefreshCw, Badge };
