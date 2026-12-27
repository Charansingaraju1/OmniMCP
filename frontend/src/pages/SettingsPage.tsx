import { useState } from "react";
import { Download, Monitor, Moon, Power, ShieldCheck, Sun } from "lucide-react";
import { api } from "../lib/api";
import type { DesktopPreferences, DesktopStatus, NavSection, SettingsInfo, ThemeMode } from "../types";
import { Badge, Button, Card, Select } from "../components/ui/primitives";

export function SettingsPage({
  settings,
  desktopPrefs,
  desktopStatus,
  themeMode,
  onChangeThemeMode,
  onUpdateDesktopPrefs,
  onQuitRelayVault,
  currentUserEmail,
  onSignOut,
  onNavigate,
}: {
  settings: SettingsInfo | null;
  desktopPrefs: DesktopPreferences | null;
  desktopStatus: DesktopStatus | null;
  themeMode: ThemeMode;
  onChangeThemeMode: (mode: ThemeMode) => void;
  onUpdateDesktopPrefs: (patch: Partial<DesktopPreferences>) => void;
  onQuitRelayVault: () => void;
  currentUserEmail?: string | null;
  onSignOut?: () => void;
  onNavigate: (section: NavSection) => void;
}) {
  const [backupError, setBackupError] = useState<string | null>(null);

  async function handleExportBackup() {
    setBackupError(null);
    try {
      const data = await api.exportConfig();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "omnimcp-backup.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setBackupError(err instanceof Error ? err.message : "Failed to export backup.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="border-b border-[var(--border)] pb-4">
        <h1 className="text-[22px] font-semibold tracking-[-0.02em]">Settings</h1>
        <p className="mt-1 text-[13px] text-[var(--text-muted)]">
          Appearance, desktop launcher behavior, gateway diagnostics, security, and application info.
        </p>
      </div>

      {/* APPEARANCE */}
      <Card className="p-5 space-y-4">
        <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
          Appearance
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {(
            [
              ["light", "Natural Pastel Light", "Warm ivory #F7F5EF with muted olive #657D60", Sun],
              ["dark", "Crimson Spotlight Dark", "Deep black #090909 with crimson #A52D2D spotlight", Moon],
              ["system", "Follow system", "Matches Windows appearance automatically", Monitor],
            ] as const
          ).map(([mode, title, desc, Icon]) => {
            const active = themeMode === mode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => onChangeThemeMode(mode)}
                className={`flex flex-col gap-1 rounded-[10px] border p-3.5 text-left transition-colors cursor-pointer ${
                  active
                    ? "border-[var(--accent)] bg-[var(--accent-soft)]/50"
                    : "border-[var(--border)] bg-[var(--bg-secondary)]/50 hover:border-[var(--border-strong)]"
                }`}
              >
                <div className="flex items-center gap-2 text-[13px] font-semibold">
                  <Icon className="h-4 w-4 text-[var(--accent-secondary)]" /> {title}
                </div>
                <div className="text-[11px] text-[var(--text-muted)]">{desc}</div>
              </button>
            );
          })}
        </div>

        {desktopPrefs && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-3 text-[13px]">
            <div>
              <div className="font-medium">Reduced motion</div>
              <div className="text-[12px] text-[var(--text-muted)]">Minimize interface and graph transitions</div>
            </div>
            <Select
              aria-label="Reduced motion preference"
              value={desktopPrefs.reduced_motion}
              onChange={(e) =>
                onUpdateDesktopPrefs({ reduced_motion: e.target.value as DesktopPreferences["reduced_motion"] })
              }
              className="w-36 py-1.5 text-[12px]"
            >
              <option value="system">Follow system</option>
              <option value="on">On</option>
              <option value="off">Off</option>
            </Select>
          </div>
        )}
      </Card>

      {/* DESKTOP EXPERIENCE */}
      {desktopPrefs && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
              Desktop experience
            </div>
            <Badge tone={desktopStatus?.runtimes.tauri_build_ready ? "success" : "neutral"}>
              {desktopStatus?.runtimes.tauri_build_ready ? "Desktop build ready" : "Local desktop mode"}
            </Badge>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-[13px]">
            {(
              [
                ["launcher_enabled", "Floating launcher", "Show compact OmniMCP launcher icon near screen edge"],
                ["launcher_always_on_top", "Always on top", "Keep launcher above other windows (OS widget)"],
                ["close_to_background", "Close to background", "Keep local MCP gateway online when closing UI"],
                ["launch_on_startup", "Launch on Windows startup", "Opt-in via desktop/relayvault-ctl.ps1"],
                ["start_minimized", "Start minimized", "Keep dashboard hidden until launcher click"],
              ] as const
            ).map(([key, title, desc]) => (
              <label
                key={key}
                className="flex items-center justify-between gap-3 rounded-[10px] border border-[var(--border)] bg-[var(--bg-secondary)]/55 px-3.5 py-2.5 cursor-pointer"
              >
                <div>
                  <div className="font-medium">{title}</div>
                  <div className="text-[11px] text-[var(--text-muted)]">{desc}</div>
                </div>
                <input
                  type="checkbox"
                  checked={Boolean(desktopPrefs[key])}
                  onChange={(e) => onUpdateDesktopPrefs({ [key]: e.target.checked })}
                />
              </label>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-3 text-[12px] text-[var(--text-muted)]">
            <span>
              Close to background keeps the MCP gateway online. Window size &amp; position remember{" "}
              <code className="font-mono">
                {desktopPrefs.window_width}×{desktopPrefs.window_height}
              </code>
              .
            </span>
            <Select
              aria-label="Floating launcher snap edge"
              value={desktopPrefs.launcher_snap_edge}
              onChange={(e) =>
                onUpdateDesktopPrefs({
                  launcher_snap_edge: e.target.value as DesktopPreferences["launcher_snap_edge"],
                })
              }
              className="w-32 py-1 text-[12px]"
            >
              <option value="right">Snap right</option>
              <option value="left">Snap left</option>
              <option value="top">Snap top</option>
              <option value="bottom">Snap bottom</option>
              <option value="none">Free drag</option>
            </Select>
          </div>
        </Card>
      )}

      {/* GATEWAY & SECURITY */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card className="p-5 space-y-3 text-[12px]">
          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">Gateway</div>
          <div className="flex justify-between border-b border-[var(--border)] py-1.5">
            <span className="text-[var(--text-muted)]">Server state</span>
            <Badge tone="success">Online</Badge>
          </div>
          <div className="flex justify-between border-b border-[var(--border)] py-1.5">
            <span className="text-[var(--text-muted)]">Local endpoint</span>
            <code className="font-mono">
              {settings ? `${settings.host}:${settings.port}/mcp` : "127.0.0.1:8000/mcp"}
            </code>
          </div>
          {desktopStatus && (
            <div className="flex justify-between border-b border-[var(--border)] py-1.5">
              <span className="text-[var(--text-muted)]">Process &amp; uptime</span>
              <span className="font-mono tabular-nums">
                PID {desktopStatus.pid} · {desktopStatus.uptime_seconds}s
              </span>
            </div>
          )}
          <div className="pt-1">
            <Button variant="secondary" size="sm" onClick={() => onNavigate("mcp-servers")}>
              Open AI client setup
            </Button>
          </div>
        </Card>

        <Card className="p-5 space-y-3 text-[12px]">
          <div className="flex items-center justify-between">
            <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">Security</div>
            {settings && (
              <Badge tone={settings.vault_probe.ok ? "success" : "danger"}>
                <ShieldCheck className="h-3 w-3" /> {settings.vault_probe.ok ? "Vault verified" : "Vault issue"}
              </Badge>
            )}
          </div>
          {settings && (
            <>
              <div className="flex justify-between border-b border-[var(--border)] py-1.5">
                <span className="text-[var(--text-muted)]">Credential vault</span>
                <code className="font-mono">{settings.vault_probe.backend}</code>
              </div>
              <div className="flex justify-between border-b border-[var(--border)] py-1.5">
                <span className="text-[var(--text-muted)]">Google OAuth</span>
                <Badge tone={settings.oauth_readiness.google_oauth_enabled ? "success" : "neutral"}>
                  {settings.oauth_readiness.google_oauth_enabled ? "Configured (PKCE + Refresh)" : "Requires .env client ID"}
                </Badge>
              </div>
              <div className="flex justify-between py-1.5">
                <span className="text-[var(--text-muted)]">Local database</span>
                <span className="truncate max-w-[200px] font-mono" title={settings.db_location}>
                  relayvault.db
                </span>
              </div>
            </>
          )}
        </Card>
      </div>

      {/* APPLICATION */}
      <Card className="p-5 space-y-3 text-[13px]">
        <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
          Application
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5 text-[12px] text-[var(--text-muted)]">
            <div>
              <strong className="text-[var(--text)]">OmniMCP</strong> v0.11.0 · Local-first (₹0 hosting)
            </div>
            <div>Previously named RelayVault. Legacy database and OS vault entries remain compatible.</div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {currentUserEmail && onSignOut && (
              <Button variant="secondary" size="sm" onClick={onSignOut}>
                Sign out ({currentUserEmail})
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={() => void handleExportBackup()}>
              <Download className="h-3.5 w-3.5" /> Export backup
            </Button>
            {!onSignOut && (
              <Button variant="danger" size="sm" onClick={onQuitRelayVault}>
                <Power className="h-3.5 w-3.5" /> Quit OmniMCP
              </Button>
            )}
          </div>
        </div>
        {backupError && <p className="text-[12px] text-[var(--danger)]">{backupError}</p>}
      </Card>
    </div>
  );
}
