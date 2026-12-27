import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { api, clearAuthToken, getAuthToken, type AuthUser } from "./lib/api";
import type {
  ActivityLog,
  ApprovalRequest,
  Connection,
  DesktopPreferences,
  DesktopStatus,
  McpSetupInfo,
  NavSection,
  Overview,
  Provider,
  SettingsInfo,
  ThemeMode,
  ToolItem,
  UsageSummary,
  WorkflowTemplate,
  Workspace,
} from "./types";
import { AppShell } from "./components/layout/AppShell";
import { AuthGate } from "./components/auth/AuthGate";
import { AddConnectionModal } from "./components/common/AddConnectionModal";
import { ToastHost, type ToastMessage } from "./components/common/Toast";
import { OverviewPage } from "./pages/OverviewPage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { McpServersPage } from "./pages/McpServersPage";
import { ToolsPage } from "./pages/ToolsPage";
import { PermissionsPage } from "./pages/PermissionsPage";
import { ActivityLogsPage } from "./pages/ActivityLogsPage";
import { UsagePage } from "./pages/UsagePage";
import { SettingsPage } from "./pages/SettingsPage";

function resolveIsDark(mode: ThemeMode): boolean {
  if (mode === "dark") return true;
  if (mode === "light") return false;
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-color-scheme: dark)").matches;
}

export function App() {
  const [section, setSection] = useState<NavSection>("overview");
  const [addOpen, setAddOpen] = useState(false);
  const [addIdentity, setAddIdentity] = useState<string | null>(null);
  const [addProviderId, setAddProviderId] = useState<string | null>(null);
  const [minimized, setMinimized] = useState(false);
  const [maximized, setMaximized] = useState(true);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const [themeMode, setThemeMode] = useState<ThemeMode>(() => {
    const saved = window.localStorage.getItem("relayvault-theme-mode");
    return saved === "light" || saved === "dark" || saved === "system" ? saved : "dark";
  });

  const [overview, setOverview] = useState<Overview | null>(null);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [connections, setConnections] = useState<Connection[]>([]);
  const [tools, setTools] = useState<ToolItem[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [logs, setLogs] = useState<ActivityLog[]>([]);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [mcpSetup, setMcpSetup] = useState<McpSetupInfo | null>(null);
  const [settings, setSettings] = useState<SettingsInfo | null>(null);
  const [desktopPrefs, setDesktopPrefs] = useState<DesktopPreferences | null>(null);
  const [desktopStatus, setDesktopStatus] = useState<DesktopStatus | null>(null);
  const [workflows, setWorkflows] = useState<WorkflowTemplate[]>([]);
  const [activityTags, setActivityTags] = useState<string[]>([
    "Stickman",
    "YouTube",
    "Affiliate Marketing",
    "Career",
    "College",
    "Personal Projects",
    "Personal Finance",
  ]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [authRequired, setAuthRequired] = useState(false);
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);

  const showToast = useCallback((tone: ToastMessage["tone"], text: string) => {
    setToast({ id: Date.now(), tone, text });
    window.setTimeout(() => setToast((cur) => (cur?.text === text ? null : cur)), 3600);
  }, []);

  useEffect(() => {
    const apply = () => {
      document.documentElement.classList.toggle("dark", resolveIsDark(themeMode));
    };
    apply();
    window.localStorage.setItem("relayvault-theme-mode", themeMode);
    if (themeMode !== "system" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [themeMode]);

  useEffect(() => {
    document.documentElement.classList.toggle("rv-reduced-motion", desktopPrefs?.reduced_motion === "on");
  }, [desktopPrefs?.reduced_motion]);

  const refreshAll = useCallback(async () => {
    try {
      const [ov, prov, ws, conn, tls, apr, lg, usg, setup, cfg, dPrefs, dStatus, wfRes] = await Promise.all([
        api.overview(),
        api.providers(),
        api.workspaces(),
        api.connections(),
        api.tools(),
        api.approvals(),
        api.logs({ limit: 150 }),
        api.usage(),
        api.mcpSetup(),
        api.settings(),
        api.desktopPreferences().catch(() => null),
        api.desktopStatus().catch(() => null),
        api.workflows().catch(() => null),
      ]);
      setOverview(ov);
      setProviders(prov);
      setWorkspaces(ws);
      setConnections(conn);
      setTools(tls);
      setApprovals(apr);
      setLogs(lg);
      setUsage(usg);
      setMcpSetup(setup);
      setSettings(cfg);
      setDesktopPrefs(dPrefs);
      setDesktopStatus(dStatus);
      if (wfRes) {
        setWorkflows(wfRes.workflows);
        setActivityTags(wfRes.activity_tags);
      }
      setLoadError(null);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Failed to connect to OmniMCP backend at 127.0.0.1:8000.");
    }
  }, []);

  useEffect(() => {
    void (async () => {
      try {
        const h = await api.health();
        const needsAuth = Boolean(h.auth_required);
        setAuthRequired(needsAuth);
        if (needsAuth) {
          if (getAuthToken()) {
            try {
              const me = await api.me();
              setCurrentUser(me);
              await refreshAll();
            } catch {
              clearAuthToken();
              setCurrentUser(null);
            }
          }
        } else {
          await refreshAll();
        }
      } catch {
        await refreshAll();
      } finally {
        setAuthChecked(true);
      }
    })();
  }, [refreshAll]);

  async function handleQuitRelayVault() {
    if (!window.confirm("Quit OmniMCP and stop the local background MCP gateway on 127.0.0.1:8000?")) return;
    try {
      const res = await fetch("/api/desktop/shutdown", {
        method: "POST",
        headers: { "X-OmniMCP-Confirm-Quit": "true" },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      showToast("info", "Graceful shutdown sent to OmniMCP backend.");
    } catch (err) {
      showToast("error", err instanceof Error ? err.message : "Failed to stop OmniMCP.");
    }
  }

  const runHealthCheck = () => {
    void api.healthCheckAll().then(() => {
      showToast("success", "Connection health check completed.");
      return refreshAll();
    });
  };

  if (authChecked && authRequired && !currentUser) {
    return (
      <MotionConfig reducedMotion={desktopPrefs?.reduced_motion === "on" ? "always" : "user"}>
        <AuthGate
          onAuthenticated={(user) => {
            setCurrentUser(user);
            void refreshAll();
          }}
        />
      </MotionConfig>
    );
  }

  function openAdd(identity: string | null = null, providerId: string | null = null) {
    setAddIdentity(identity);
    setAddProviderId(providerId);
    setAddOpen(true);
  }

  return (
    <MotionConfig reducedMotion={desktopPrefs?.reduced_motion === "on" ? "always" : "user"}>
      <AppShell
        active={section}
        onNavigate={setSection}
        pendingApprovals={overview?.pending_approvals ?? 0}
        attentionCount={overview?.attention_connections ?? 0}
        activeConnections={overview?.healthy_connections ?? 0}
        workspaceCount={overview?.active_workspaces ?? workspaces.length}
        toolCount={overview?.available_tools ?? tools.length}
        gatewayOnline={!loadError}
        themeMode={themeMode}
        onChangeThemeMode={setThemeMode}
        floatingLauncherEnabled={desktopPrefs?.launcher_enabled ?? true}
        minimized={minimized}
        maximized={maximized}
        onMinimize={() => {
          setMinimized(true);
          showToast("info", "Minimized to floating launcher. Local MCP gateway remains active.");
        }}
        onToggleMaximize={() => setMaximized((m) => !m)}
        onCloseToBackground={() => {
          if (desktopPrefs?.close_to_background ?? true) {
            setMinimized(true);
            showToast("info", "Dashboard hidden — MCP gateway stays available in the background.");
          } else {
            void handleQuitRelayVault();
          }
        }}
        onRestore={() => setMinimized(false)}
        onCheckHealth={runHealthCheck}
        onQuit={() => void handleQuitRelayVault()}
      >
        {loadError && (
          <div className="rounded-[10px] border border-[var(--danger-dot)] bg-[var(--danger-bg)] px-4 py-3 text-[13px] text-[var(--danger)]">
            {loadError}
          </div>
        )}

        <AnimatePresence mode="wait">
          <motion.div
            key={section}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -2 }}
            transition={{ duration: 0.16, ease: [0.2, 0, 0, 1] }}
          >
            {section === "overview" && (
              <OverviewPage
                overview={overview}
                connections={connections}
                workspaces={workspaces}
                onNavigate={setSection}
                onAddConnection={() => openAdd(null)}
                onRunDiagnostics={runHealthCheck}
              />
            )}
            {section === "connections" && (
              <ConnectionsPage
                connections={connections}
                providers={providers}
                workspaces={workspaces}
                usage={usage}
                workflows={workflows}
                activityTags={activityTags}
                savedPositions={desktopPrefs?.map_node_positions}
                onSavePositions={(positions) => {
                  void api.updateDesktopPreferences({ map_node_positions: positions }).then((updated) => {
                    setDesktopPrefs(updated);
                  });
                }}
                onChanged={() => void refreshAll()}
                onAddConnection={() => openAdd(null)}
                onAddForAccount={(identity, providerId) => openAdd(identity, providerId ?? null)}
                onNavigate={setSection}
              />
            )}
            {section === "mcp-servers" && (
              <McpServersPage
                setup={mcpSetup}
                connections={connections}
                onAddConnection={() => setAddOpen(true)}
                onChanged={() => void refreshAll()}
              />
            )}
            {section === "tools" && (
              <ToolsPage
                tools={tools}
                connections={connections}
                onChanged={() => void refreshAll()}
                onNavigate={setSection}
              />
            )}
            {section === "permissions" && (
              <PermissionsPage
                approvals={approvals}
                connections={connections}
                onChanged={() => void refreshAll()}
              />
            )}
            {section === "logs" && <ActivityLogsPage logs={logs} connections={connections} />}
            {section === "usage" && <UsagePage usage={usage} />}
            {section === "settings" && (
              <SettingsPage
                settings={settings}
                desktopPrefs={desktopPrefs}
                desktopStatus={desktopStatus}
                themeMode={themeMode}
                onChangeThemeMode={setThemeMode}
                onUpdateDesktopPrefs={(patch) => {
                  void api.updateDesktopPreferences(patch).then((updated) => {
                    setDesktopPrefs(updated);
                    showToast("success", "Desktop preference saved.");
                  });
                }}
                onQuitRelayVault={() => void handleQuitRelayVault()}
                currentUserEmail={currentUser?.email ?? null}
                onSignOut={
                  authRequired
                    ? () => {
                        clearAuthToken();
                        setCurrentUser(null);
                      }
                    : undefined
                }
                onNavigate={setSection}
              />
            )}
          </motion.div>
        </AnimatePresence>

        <AddConnectionModal
          open={addOpen}
          onClose={() => setAddOpen(false)}
          providers={providers}
          workspaces={workspaces}
          connections={connections}
          initialAccountIdentity={addIdentity}
          initialProviderId={addProviderId}
          onCreated={() => {
            showToast("success", "Connection added to OmniMCP.");
            void refreshAll();
          }}
          onGoToTools={() => setSection("tools")}
        />

        <ToastHost toast={toast} onDismiss={() => setToast(null)} />
      </AppShell>
    </MotionConfig>
  );
}

export default App;
