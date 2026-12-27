import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  ExternalLink,
  LayoutDashboard,
  Link2,
  Maximize2,
  Menu,
  Minimize2,
  Minus,
  Monitor,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Power,
  ReceiptText,
  RefreshCw,
  Server,
  Settings,
  ShieldCheck,
  Sun,
  Wrench,
  X,
} from "lucide-react";
import type { NavSection, ThemeMode } from "../../types";
import { cn } from "../../lib/utils";
import { RelayVaultLogo } from "../common/RelayVaultLogo";
import { RelayNetCanvas } from "../common/RelayNetCanvas";
import { Badge } from "../ui/primitives";

interface NavGroup {
  heading: string;
  items: Array<{ id: NavSection; label: string; icon: React.ComponentType<{ className?: string }> }>;
}

const NAV_GROUPS: NavGroup[] = [
  {
    heading: "GENERAL",
    items: [
      { id: "overview", label: "Overview", icon: LayoutDashboard },
      { id: "connections", label: "Connections", icon: Link2 },
    ],
  },
  {
    heading: "MCP",
    items: [
      { id: "mcp-servers", label: "MCP Servers", icon: Server },
      { id: "tools", label: "Available Tools", icon: Wrench },
    ],
  },
  {
    heading: "SECURITY",
    items: [
      { id: "permissions", label: "Permissions", icon: ShieldCheck },
      { id: "logs", label: "Activity Logs", icon: ReceiptText },
    ],
  },
  {
    heading: "SYSTEM",
    items: [
      { id: "usage", label: "Usage", icon: BarChart3 },
      { id: "settings", label: "Settings", icon: Settings },
    ],
  },
];

export function AppShell({
  active,
  onNavigate,
  pendingApprovals,
  attentionCount,
  activeConnections,
  toolCount,
  gatewayOnline,
  themeMode,
  onChangeThemeMode,
  floatingLauncherEnabled,
  minimized,
  maximized,
  onMinimize,
  onToggleMaximize,
  onCloseToBackground,
  onRestore,
  onCheckHealth,
  onQuit,
  children,
}: {
  active: NavSection;
  onNavigate: (section: NavSection) => void;
  pendingApprovals: number;
  attentionCount: number;
  activeConnections: number;
  workspaceCount?: number;
  toolCount: number;
  gatewayOnline: boolean;
  themeMode: ThemeMode;
  onChangeThemeMode: (mode: ThemeMode) => void;
  floatingLauncherEnabled: boolean;
  minimized: boolean;
  maximized: boolean;
  onMinimize: () => void;
  onToggleMaximize: () => void;
  onCloseToBackground: () => void;
  onRestore: () => void;
  onCheckHealth: () => void;
  onQuit: () => void;
  children: React.ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [trayOpen, setTrayOpen] = useState(false);

  const isDark =
    themeMode === "dark" ||
    (themeMode === "system" && typeof window !== "undefined" && window.matchMedia?.("(prefers-color-scheme: dark)").matches);

  const toggleTheme = () => onChangeThemeMode(isDark ? "light" : "dark");

  const renderSidebar = (isMobile: boolean) => {
    const isNarrow = collapsed && !isMobile;
    return (
      <div className="flex h-full flex-col justify-between bg-[var(--sidebar)] p-3">
        <nav className="flex flex-col gap-5 overflow-y-auto" aria-label="Primary navigation">
          {NAV_GROUPS.map((group) => (
            <div key={group.heading} className="flex flex-col gap-0.5">
              {!isNarrow && (
                <span className="px-2 py-1 text-[11px] font-medium tracking-[0.05em] text-[var(--text-muted)]">
                  {group.heading}
                </span>
              )}
              {group.items.map(({ id, label, icon: Icon }) => {
                const isActive = active === id;
                return (
                  <button
                    key={id}
                    type="button"
                    title={isNarrow ? label : undefined}
                    onClick={() => {
                      onNavigate(id);
                      setMobileOpen(false);
                    }}
                    className={cn(
                      "flex w-full items-center rounded-[8px] px-2 py-1.5 text-[12px] font-medium transition-colors duration-120 cursor-pointer",
                      isNarrow ? "justify-center" : "justify-between",
                      isActive
                        ? "bg-[var(--accent-soft)] text-[var(--accent-ink)]"
                        : "text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)]"
                    )}
                  >
                    <span className="flex items-center gap-2 min-w-0">
                      <Icon className="h-[17px] w-[17px] shrink-0" />
                      {!isNarrow && <span className="truncate">{label}</span>}
                    </span>
                    {!isNarrow && id === "permissions" && pendingApprovals > 0 && (
                      <Badge tone="warning">{pendingApprovals}</Badge>
                    )}
                    {!isNarrow && id === "connections" && attentionCount > 0 && (
                      <Badge tone="warning">{attentionCount}</Badge>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="mt-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface)] p-3">
          {!isNarrow ? (
            <div className="flex flex-col gap-1">
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-[12px] font-medium text-[var(--text)]">
                  <span
                    className={cn(
                      "h-2 w-2 rounded-full",
                      gatewayOnline ? "bg-[var(--healthy-dot)]" : "bg-[var(--danger-dot)]"
                    )}
                  />
                  {gatewayOnline ? "Gateway Healthy" : "Gateway Offline"}
                </span>
                <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">:8000</span>
              </div>
              <span className="text-[11px] text-[var(--text-muted)]">
                {activeConnections} active · {toolCount} tools ready
              </span>
            </div>
          ) : (
            <div className="flex justify-center" title={gatewayOnline ? "Gateway Healthy (:8000)" : "Gateway Offline"}>
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  gatewayOnline ? "bg-[var(--healthy-dot)]" : "bg-[var(--danger-dot)]"
                )}
              />
            </div>
          )}
        </div>
      </div>
    );
  };

  const healthDot = !gatewayOnline
    ? "bg-[var(--danger-dot)]"
    : attentionCount > 0
      ? "bg-[var(--warning-dot)]"
      : "bg-[var(--healthy-dot)]";

  return (
    <div className="relative flex h-full w-full flex-col overflow-hidden bg-[var(--bg)] text-[var(--text)]">
      <AnimatePresence>
        {!minimized && (
          <motion.div
            key="desktop-window"
            initial={{ opacity: 0, scale: 0.99 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.97, y: 10 }}
            transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}
            className="flex h-full w-full flex-col overflow-hidden"
          >
            {/* 40px Desktop Application Title Bar */}
            <header className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border)] bg-[var(--sidebar)] px-4 select-none">
              <div className="flex items-center gap-2 min-w-0">
                <button
                  type="button"
                  aria-label="Open navigation"
                  onClick={() => setMobileOpen(true)}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] lg:hidden cursor-pointer"
                >
                  <Menu className="h-4 w-4" />
                </button>
                <div className="flex h-5 w-5 items-center justify-center">
                  <RelayVaultLogo className="h-4 w-4" />
                </div>
                <span className="text-[13px] font-semibold tracking-[-0.01em]">OmniMCP</span>
                <span className="hidden text-[12px] text-[var(--text-muted)] sm:inline">
                  · Everything connected. One gateway.
                </span>
              </div>

              <div className="flex items-center gap-1">
                {/* 3-way Theme Switcher: Light / Dark / System */}
                <div
                  className="hidden items-center rounded-[7px] border border-[var(--border)] bg-[var(--bg)] p-0.5 sm:inline-flex"
                  role="group"
                  aria-label="Theme switcher"
                >
                  {(
                    [
                      ["light", "Light", Sun],
                      ["dark", "Dark", Moon],
                      ["system", "System", Monitor],
                    ] as const
                  ).map(([mode, label, Icon]) => (
                    <button
                      key={mode}
                      type="button"
                      title={`${label} theme`}
                      aria-label={`${label} theme`}
                      aria-pressed={themeMode === mode}
                      onClick={() => onChangeThemeMode(mode)}
                      className={cn(
                        "inline-flex h-5 w-6 items-center justify-center rounded-[5px] transition-colors cursor-pointer",
                        themeMode === mode
                          ? "bg-[var(--accent-soft)] text-[var(--accent-ink)]"
                          : "text-[var(--text-muted)] hover:text-[var(--text)]"
                      )}
                    >
                      <Icon className="h-3.5 w-3.5" />
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  aria-label="Toggle dark or light theme"
                  title={isDark ? "Switch to Natural Pastel Light" : "Switch to Crimson Spotlight Dark"}
                  onClick={toggleTheme}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] sm:hidden cursor-pointer"
                >
                  {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                </button>
                <button
                  type="button"
                  aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                  title="Toggle sidebar"
                  onClick={() => setCollapsed((c) => !c)}
                  className="hidden h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] lg:inline-flex cursor-pointer"
                >
                  {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
                </button>
                <div className="mx-1 h-4 w-px bg-[var(--border)]" />
                <button
                  type="button"
                  aria-label="Minimize to launcher"
                  title="Minimize to Floating Launcher"
                  onClick={onMinimize}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] cursor-pointer"
                >
                  <Minus className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  aria-label={maximized ? "Restore window" : "Maximize window"}
                  title={maximized ? "Restore window" : "Maximize window"}
                  onClick={onToggleMaximize}
                  className="hidden h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] sm:inline-flex cursor-pointer"
                >
                  {maximized ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
                </button>
                <button
                  type="button"
                  aria-label="Close to background"
                  title="Close to Background"
                  onClick={onCloseToBackground}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--text-muted)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger)] cursor-pointer"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </header>

            <div className="flex min-h-0 flex-1 overflow-hidden">
              <aside
                className={cn(
                  "hidden shrink-0 border-r border-[var(--border)] transition-[width] duration-150 ease-out lg:block",
                  collapsed ? "w-[64px]" : "w-[228px]"
                )}
              >
                {renderSidebar(false)}
              </aside>

              <AnimatePresence>
                {mobileOpen && (
                  <motion.div
                    key="mobile-drawer"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="fixed inset-0 z-40 flex lg:hidden"
                  >
                    <div className="w-[228px] border-r border-[var(--border)] bg-[var(--sidebar)] shadow-xl">
                      {renderSidebar(true)}
                    </div>
                    <div className="flex-1 bg-black/50" onClick={() => setMobileOpen(false)} />
                  </motion.div>
                )}
              </AnimatePresence>

              <main className="flex-1 min-w-0 overflow-y-auto p-6 lg:p-[28px]">
                <div className="mx-auto flex max-w-[1160px] flex-col gap-6">{children}</div>
              </main>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Minimized Launcher & System Tray View */}
      {minimized && (
        <div className="relative flex flex-1 flex-col justify-between overflow-hidden bg-[var(--bg)]">
          <RelayNetCanvas opacity={0.5} />
          <div className="relative z-10 flex flex-1 flex-col items-center justify-center p-7">
            <div className="rv-spotlight w-full max-w-lg rounded-[12px] border border-[var(--border)] bg-[var(--surface)]/92 p-6 space-y-4 backdrop-blur-sm">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-[var(--accent-soft)]">
                    <RelayVaultLogo className="h-5 w-5" />
                  </div>
                  <div>
                    <h1 className="text-[18px] font-semibold tracking-[-0.015em]">OmniMCP is running in the background</h1>
                    <p className="text-[13px] text-[var(--text-muted)]">Everything connected. One gateway.</p>
                  </div>
                </div>
                <button
                  type="button"
                  aria-label="Toggle theme"
                  onClick={toggleTheme}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-[8px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] cursor-pointer"
                >
                  {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                </button>
              </div>

              <p className="text-[13px] leading-[18px] text-[var(--text-muted)]">
                OmniMCP remains accessible from this floating launcher while the local MCP gateway continues serving Google Antigravity, Claude Code, Claude Desktop, and OpenAI Codex in the background.
              </p>

              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] p-3">
                  <div className="flex items-center gap-1.5 text-[13px] font-semibold">
                    <span className={cn("h-2 w-2 rounded-full", healthDot)} />
                    {gatewayOnline ? "Gateway Active" : "Offline"}
                  </div>
                  <p className="mt-0.5 font-mono text-[12px] tabular-nums text-[var(--text-muted)]">127.0.0.1:8000</p>
                </div>
                <div className="rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] p-3">
                  <div className="flex items-center gap-1.5 text-[13px] font-semibold">
                    <Link2 className="h-4 w-4 text-[var(--accent-secondary)]" />
                    {activeConnections} Active
                  </div>
                  <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">
                    {toolCount} tools ready
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-3">
                <span className="text-[12px] text-[var(--text-muted)]">
                  Click the floating launcher on the right edge to reopen
                </span>
                <button
                  type="button"
                  onClick={onRestore}
                  className="inline-flex items-center gap-2 rounded-[8px] bg-[var(--accent)] px-4 py-2 text-[12px] font-medium text-[var(--accent-fg)] hover:bg-[var(--accent-hover)] cursor-pointer"
                >
                  Expand App
                </button>
              </div>
            </div>
          </div>

          {floatingLauncherEnabled && (
            <div className="fixed right-6 top-1/2 z-30 -translate-y-1/2">
              <motion.button
                type="button"
                whileHover={{ scale: 1.03 }}
                onClick={onRestore}
                aria-label="Open OmniMCP Dashboard"
                className="flex items-center gap-3 rounded-full border border-[var(--border)] bg-[var(--surface)] py-2.5 pl-3 pr-4 shadow-[var(--shadow-float)] transition-colors hover:border-[var(--accent)] cursor-pointer"
              >
                <div className="relative flex h-8 w-8 items-center justify-center rounded-full bg-[var(--accent-soft)]">
                  <RelayVaultLogo className="h-[18px] w-[18px]" />
                  <span
                    className={cn(
                      "absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full ring-2 ring-[var(--surface)]",
                      healthDot
                    )}
                  />
                </div>
                <div className="text-left">
                  <div className="text-[13px] font-semibold leading-4">OmniMCP</div>
                  <div className="font-mono text-[11px] text-[var(--text-muted)] tabular-nums">
                    {activeConnections} active · :8000
                  </div>
                </div>
              </motion.button>
            </div>
          )}

          {trayOpen && (
            <div className="fixed bottom-14 right-6 z-30 flex w-64 flex-col gap-1 rounded-[10px] border border-[var(--border)] bg-[var(--surface)] p-2 shadow-[var(--shadow-float)]">
              <div className="flex items-center justify-between border-b border-[var(--border)] px-2 py-1.5">
                <span className="text-[13px] font-semibold">OmniMCP Tray</span>
                <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--healthy)]">
                  <span className={cn("h-1.5 w-1.5 rounded-full", healthDot)} />
                  {gatewayOnline ? "Running" : "Stopped"}
                </span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setTrayOpen(false);
                  onRestore();
                }}
                className="flex w-full items-center justify-between rounded-[6px] px-2 py-1.5 text-[13px] hover:bg-[var(--surface-muted)] cursor-pointer"
              >
                <span>Open Dashboard</span>
                <ExternalLink className="h-3.5 w-3.5 text-[var(--text-muted)]" />
              </button>
              <div className="flex items-center justify-between px-2 py-1.5 text-[13px] text-[var(--text-muted)]">
                <span>Gateway Port</span>
                <span className="font-mono text-[12px] tabular-nums">8000</span>
              </div>
              <button
                type="button"
                onClick={onCheckHealth}
                className="flex w-full items-center justify-between rounded-[6px] px-2 py-1.5 text-[13px] text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] cursor-pointer"
              >
                <span>Check Health</span>
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
              <div className="mt-1 border-t border-[var(--border)] pt-1">
                <button
                  type="button"
                  onClick={onQuit}
                  className="flex w-full items-center justify-between rounded-[6px] px-2 py-1.5 text-[13px] text-[var(--danger)] hover:bg-[var(--danger-bg)] cursor-pointer"
                >
                  <span>Quit OmniMCP</span>
                  <Power className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}

          <footer className="relative z-10 flex h-11 shrink-0 items-center justify-between border-t border-[var(--border)] bg-[var(--sidebar)] px-6">
            <div className="flex items-center gap-2 text-[12px] text-[var(--text-muted)]">
              <Activity className="h-4 w-4" />
              <span>Local Background Gateway</span>
            </div>
            <button
              type="button"
              onClick={() => setTrayOpen((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[12px] font-medium cursor-pointer"
            >
              <span className={cn("h-2 w-2 rounded-full", healthDot)} />
              OmniMCP
            </button>
          </footer>
        </div>
      )}
    </div>
  );
}
