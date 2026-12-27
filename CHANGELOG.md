# Changelog

All notable changes to OmniMCP (previously RelayVault) are recorded here.

## [0.11.0-omnimcp-hub] — 2026-12-26

### Added
- **Milestone 1 (Google Ecosystem + Auto-Refresh):** `refresh_google_token()` + `_require_google_token()` automatic OAuth token refresh; expanded Gmail (`list_unread_emails`, `list_attachments`), Drive (`get_file_metadata`, `export_google_doc`), Sheets (`get_spreadsheet_metadata`, `update_range`), Calendar (`create_event`); new `RealGoogleDocsAdapter` and `RealGoogleTasksAdapter`; "Sign in with Google" triggers in UI.
- **Milestone 2 (GitHub + Vercel + Cloudflare):** Expanded `RealGitHubAdapter` (search, read file, branches, commits, PRs, Actions runs, releases, approval-gated branch/PR); new `RealVercelAdapter` (strips env var secret values completely; approval-gated prod redeploy/delete); new `RealCloudflareAdapter` (accounts, zones, DNS, Workers, Pages, approval-gated DNS create/delete); official remote MCP presets (`GET /api/mcp/presets` for `github_mcp`, `vercel_mcp`, `cloudflare_mcp`).
- **Milestone 3 (YouTube + Zapier + Affiliate):** New `RealYouTubeAdapter` (channel info, videos, metadata, playlists, comments, analytics, 0-quota local `prepare_video_metadata`, approval-gated metadata/comment updates); Affiliate Marketing MCP/template support.
- **Milestone 4 (Activity Tags & Workflows):** Non-destructive `activity_tags` in `config_json`, `GET /api/workflows`, activity tag filter and `Workflow Packs` UI panel for Stickman, YouTube, Affiliate Marketing, Career, College, Personal Projects, and Personal Finance.
- **Milestone 5 (Multi-Client Configs):** `MCP Servers → Connect to AI` generates secret-free configs for **Google Antigravity**, **Claude Code**, **Claude Desktop**, and **OpenAI Codex** (TOML).

### Changed
- Rebranded visible app/API/MCP name from `RelayVault` to `OmniMCP` (`Everything connected. One gateway.`) while preserving legacy `relayvault.db`, `WinVaultKeyring` service `"RelayVault"`, and `X-RelayVault-Confirm-Quit` compatibility alongside `X-OmniMCP-Confirm-Quit`.
- Restored **Natural Pastel Light** & **Crimson Spotlight Dark** dual-theme CSS tokens with 3-way `Light / Dark / System` title-bar switcher, adaptive `RelayNetCanvas` mesh, 8-page sidebar (no visible `Workspaces` tab), 4-column `ConnectionMap` (`Account → Apps & MCP → OmniMCP → AI Clients`), and 12-category searchable `AddConnectionModal`.

### Security
- Percent-encoded dynamic URL path segments across all native adapters (`quote(..., safe="")`).
- Verified Vercel env var values are stripped before returning to callers/AI models.

## [0.1.0-phase1] — 2026-12-22

### Added
- FastAPI backend with 16 modular gateway services, SQLite WAL database, and Alembic `0001_initial_schema` migration.
- OS-backed Credential Vault (`keyring` / `WinVaultKeyring` on Windows) storing only `credential_ref` pointers in SQLite.
- Multi-workspace & multi-account registry with synthetic Phase 1 mock adapters (`gmail_mock`, `gdrive_mock`, `github_mock`).
- Runnable mock external MCP servers (`mock_zapier_stdio.py` over `stdio`, `mock_notes_http.py` over `Streamable HTTP`).
- RelayVault dual-role MCP gateway (`app.mcp_stdio` + Streamable HTTP `/mcp`) with 11 management/fallback tools, dynamic collision-free namespaced tools, and strict exclusion of `approve_action` from MCP.
- Security hardening: parameter-bound single-use human approvals, read-only defaults, ambiguity refusal, secret redaction, prompt-injection untrusted-data envelope, SSRF URL checks, shell-free local stdio validation with explicit user approval, loopback Host/Origin guards, and per-connection rate limiting.
- React + TypeScript + Vite + Tailwind CSS v4 dashboard (9 views, dark/light modes, Add Connection modal & JSON import preview).
- One-command PowerShell scripts (`start.ps1`, `start-mcp.ps1`) and 27 automated tests (25 backend pytest + 2 frontend vitest).

### Fixed
- Registered exact `/mcp` and `/mcp/` ASGI routes ahead of the GET-only SPA fallback so `POST /mcp` Streamable HTTP requests succeed instead of returning `405 Method Not Allowed`.
- Migrated downstream HTTP MCP client to `streamable_http_client` with explicit `verify=True`.

## [0.2.0-ui-3d] — 2026-12-22

### Added
- Installed `three@0.188.0`, `@types/three`, and `framer-motion@15.0.3` (code-split into dedicated Vite chunks).
- Built interactive WebGL 3D `GatewayVaultScene` on Overview rendering the user's real live connections, workspaces, health colors, animated data-packet relay beams, orbit drag, Pause/Play, Camera Reset, raycast tooltips, and SVG fallback for non-WebGL environments.
- Upgraded visual system to Spatial Glass ("Architectural Obsidian & Electric Cyan" dark / "Frosted Porcelain & Cobalt" light) with **Space Grotesk**, **Inter**, and **JetBrains Mono** typography, atmospheric radial dot-grid backdrop, floating frosted sidebar with shared-element `layoutId` pill indicator, pulsing `Gateway Online` dot, 3D tilt-glass `DepthCard` surfaces with cursor specular sheen, spring-animated `AnimatedNumber` KPIs, and `AnimatePresence` page/modal transitions.
- Fixed singular/plural `"1 call"` wording in `UsagePage`.

## [0.3.0-ui-fullbleed] — 2026-12-22

### Changed
- Moved `GatewayVaultScene` to a fixed full-bleed viewport background (`1440×900`+) anchored right-of-center & elevated so the hero headline and lower KPI cards stay crystal clear, with smooth window mouse parallax, dimmed reading opacity on denser views, and a Pause/Play 3D toggle in the header.
- Replaced cramped jargon-heavy copy and gradient display text with **Plus Jakarta Sans** + **Inter** + **JetBrains Mono** editorial typography, pure high-contrast ink buttons, an airy transparent Overview hero, 4 clean KPI tiles, and softer contrast scrims tuned for both dark and light modes.
- Fixed `"1 needs attention"` singular/plural grammar in `OverviewPage` and unified `"Add connection"` casing.

## [0.4.0-desktop-lifecycle] — 2026-12-22

### Added
- Backend desktop preferences persistence in SQLite `app_settings` (`GET/PATCH /api/desktop/preferences`), runtime status (`GET /api/desktop/status`), and explicit-header-guarded graceful shutdown (`POST /api/desktop/shutdown`).
- Single-instance PID lockfile, port-conflict detection (`free` / `relayvault` / `conflict`), and runtime detection (`app/services/lifecycle.py`).
- Zero-dependency Windows desktop companion (`desktop/floating_launcher.py` using stdlib `tkinter` + `desktop/relayvault-ctl.ps1` using standalone Edge/Chrome `--app=` windows and opt-in Windows Startup).
- Complete Tauri 2 evaluation & lifecycle documentation (`DESKTOP.md`) plus uncompiled least-privilege `src-tauri/` scaffold (`Cargo.toml`, `tauri.conf.json`, `capabilities/default.json`, `src/lib.rs`, `src/main.rs`).
- Automated tests (`tests/test_desktop_and_concurrency.py`) verifying desktop preferences, shutdown guard, PID/port conflict detection, launcher clamping/snapping, and concurrent `app.mcp_stdio` Antigravity clients sharing one SQLite WAL DB.

## [0.5.0-stitch-design-system] — 2026-12-22

### Changed
- Implemented the uploaded Google Stitch design system (`relayvault_design_system.md` from `stitch_relayvault_mcp_gateway_desktop.zip`): deep obsidian zinc neutrals (`#09090B`/`#18181B` dark, `#FAFAFA`/`#FFFFFF` light), single crisp violet accent (`#7C3AED`/`#8B5CF6`), zero decorative gradients or neon glow blobs, **Inter** + **Red Hat Mono** (`tabular-nums`), `36px` custom desktop title bar, collapsible `228px` sidebar with `GENERAL`/`MCP`/`SECURITY`/`SYSTEM` uppercase section headers, `max-w-[1120px]` canvas, flat tonal hairline panels, crisp `6px–12px` corner radii, and `120ms`/`220ms`/`160ms` motion curves.
- Removed the unused Three.js backdrop mount from `App.tsx` to honor the Stitch spec and shrink the production JS bundle (~`164 kB` gzipped total across app + motion + CSS).
- Wired `SettingsPage` **Desktop & Floating Launcher** controls directly to `GET/PATCH /api/desktop/preferences` and `GET /api/desktop/status` (floating launcher, always-on-top, opt-in startup/start-minimized, snap edge, reduced motion, live runtime status).
- Unified `"Demo"` badge wording per the Stitch voice guidelines.

## [0.6.0-dual-theme-connection-map] — 2026-12-22

### Changed
- Replaced the Stitch violet palette with two full themes (**Natural Pastel Light**: `#F7F5EF`/`#EEECE4`/`#FFFFFF`/`#657D60`/`#D8A99B` and **Crimson Spotlight Dark**: `#090909`/`#101010`/`#171313`/`#351B19`/`#A52D2D`/`#D84A40`) plus a 3-way title-bar switcher (`Light` / `Dark` / `Follow system`). Zero purple.
- Consolidated Workspaces into an **8-page sidebar** (`GENERAL`: Overview, Connections; `MCP`: MCP Servers, Available Tools; `SECURITY`: Permissions, Activity Logs; `SYSTEM`: Usage, Settings) with desktop title-bar controls (`Minimize` to floating launcher, `Maximize`/`Restore`, `Close to background`) and an original geometric `RelayVaultLogo` emblem.
- Built the signature **Connections Map View (default) + List View** (`Account Identity [actual email] → Apps & MCP Servers → RelayVault Gateway → AI Clients`) with draggable nodes, pan/zoom, bounding-box auto-fit (`Fit` button), auto-layout, expand/collapse account branches, search/account/app/health filters, real-activity-only animated edges, and a click-to-inspect drawer.
- Built the **6-step Add Connection guided wizard** (existing email account vs new account, supported methods, least-privilege permissions, visual preview, success).
- Upgraded Overview (refined spotlight header + genuine metrics + quick actions), MCP Servers (expandable Advanced details), Tools (explicit executing account email), Permissions (visually distinct dashed approval cards), Activity Logs (expandable detail rows), Usage (honest third-party quota notice), and Settings (`APPEARANCE`, `DESKTOP EXPERIENCE`, `GATEWAY`, `SECURITY`, `APPLICATION` with `Quit RelayVault`).
- Fixed Connection Map auto-fit scaling, `1 tool`/`1 call` grammar, and floating launcher orb overlap (now appears cleanly when minimized).

## [0.7.0-persistence-and-docs] — 2026-12-22

### Added
- Persisted `close_to_background` (`bool`, default `true`) and `map_node_positions` (`dict[str, dict[str, float]]`) in SQLite `app_settings` via `GET/PATCH /api/desktop/preferences` (visual layout only; never alters auth or routing).
- Added **Close to background** toggle under `Settings → DESKTOP EXPERIENCE` and wired title-bar close behavior (`hide` when enabled, explicit quit when disabled).
- Added honesty notice in `AddConnectionModal` Step 4 clarifying that visual grouping under an existing email never bypasses separate provider authorization.

### Changed
- Replaced generic `workspace_name` subtitles on `ConnectionMap` account nodes with `Demo identity` / `Account email` / `Verified ID`.
- Refreshed `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `ROADMAP.md`, and `PROGRESS.md` to match the 8-page dual-theme Connection Map and desktop companion architecture, with a clean `106`-file secret-hygiene scan (`0` hits, `0` stray `.env`/`.db` files).

### Verified
- Backend: `ruff` (0 errors), `mypy` (0 issues across 39 files), `pytest` (`29 passed, 1 warning`).
- Frontend: `tsc --noEmit` (0 errors), `vitest` (`2 passed (2)`), `vite build` (`104.39 kB` gzip app bundle).

## [0.8.0-account-list-and-backups] — 2026-12-25

### Added
- **3-column Connection Map:** Removed `Antigravity` and `Other clients` nodes from the **Connections** map so it ends cleanly at **RelayVault** (`Account → Apps & MCP → RelayVault`).
- **Tabbed Account List View:** Left-rail account tabs showing username/nickname + email ID in `Plus Jakarta Sans` / `JetBrains Mono`; right pane shows **Connected apps**, **Not connected yet** (`Connect` opens wizard at Step 3 + muted `Planned`), **inline label rename** (`PATCH /api/connections/{id}`), and a **masked `password` OS-vault credential input** (`POST /api/connections/{id}/credential`, never stored in SQLite or logs).
- **Check All** health-check trigger on **Connections** showing healthy vs attention counts.
- **Export JSON** button on **Activity Logs** downloading filtered redacted logs locally.
- **Secret-free config backup:** `GET /api/export/config` + **Export backup** button in **Settings** exporting workspaces, connections (without `credential_ref` or secrets), and desktop preferences.

### Fixed
- Added `X-RelayVault-Confirm-Quit` to FastAPI `CORSMiddleware` `allow_headers` so `Quit RelayVault` works cleanly across loopback Vite dev (`127.0.0.1:5174`) as well as `127.0.0.1:8000`.
- Updated `SettingsPage` version string to `v0.8.0-desktop-preview` and FastAPI version to `0.8.0`.
- Broadened `McpServersPage` and `UsagePage` empty-state wording to reference any compatible MCP client.

## [0.9.0-stitch-complete] — 2026-12-25

### Changed
- Switched the full UI back to the user-confirmed **Google Stitch** design system: obsidian zinc `#09090B`/`#111114`/`#18181B` dark + crisp `#FAFAFA`/`#FFFFFF`/`#F4F4F5` light, violet `#7C3AED`/`#8B5CF6` accent, **Inter** + **Red Hat Mono**, hexagonal RelayVault logo mark, `36px` title bar, and collapsible `228px` **9-page sidebar** (including **Workspaces**).
- Rebuilt **State 1: Minimized Launcher** with the desktop guide card, right-edge floating pill launcher (`{N} active · :8000`), and clickable bottom-right **System Tray popover** (`Open Dashboard`, `Gateway Port 8000`, `Check Health`, `Quit RelayVault`).
- Rebuilt **Overview** (4 live KPI cards, `Connection Health` list, `Quick Actions`, `Recent Activity` table), **Connections** (`Grid` / `Table` toggle, `Live` / `Loading` / `Empty` / `Error` state switcher, `Check All`, and connection inspector modal preserving Rename + masked OS-vault credential input), **Add Connection** 6-step Stitch wizard (`1. Provider → 2. Method → 3. Authorize → 4. Workspace → 5. Permissions → 6. Done`), and wired **Workspaces** back into active navigation.
- Synced FastAPI & `SettingsPage` version to `0.9.0`.

## [0.10.0-cloud-ready] — 2026-12-25

### Added
- **Aiven PostgreSQL + Render + Vercel cloud mode** (local-first mode stays the default with zero behavior change!):
  - Postgres URL normalization (`postgres://` / `postgresql://` → `postgresql+psycopg://`) and pool cap (`pool_size=5, max_overflow=5`) respecting Aiven's 20-connection free-tier limit.
  - Alembic migration `0002_cloud_auth_and_vault` adding `users`, `encrypted_secrets`, and nullable `owner_user_id` on `workspaces` and `connections` (dropping cross-tenant unique constraints on aliases/names).
  - `EncryptedDatabaseVault` using `cryptography.fernet.Fernet` (`RELAYVAULT_MASTER_KEY`) so secrets are never stored plaintext in PostgreSQL.
  - Multi-user auth (`app/services/auth_service.py`: stdlib `hashlib.scrypt` + HS256 JWT) with `/api/auth/register`, `/api/auth/login`, `/api/auth/me`, and strict tenant isolation across workspaces, connections, tools, approvals, activity logs, usage, and backups.
  - Cloud security guards: fail-closed boot check for missing `RELAYVAULT_JWT_SECRET`/`RELAYVAULT_MASTER_KEY`, explicit `RELAYVAULT_ALLOWED_HOSTS`, `stdio` MCP commands hard-blocked, and `/api/desktop/status` + `/api/desktop/shutdown` disabled in cloud mode.
  - Frontend `VITE_API_URL` support, Bearer JWT injection, and Stitch-styled `AuthGate` (shown only when `/api/health` reports `auth_required: true`).
  - Deployment files: [backend/Dockerfile](backend/Dockerfile), [backend/.dockerignore](backend/.dockerignore), [render.yaml](render.yaml), [frontend/vercel.json](frontend/vercel.json), and [CLOUD_DEPLOY.md](CLOUD_DEPLOY.md).
  - Automated tests in `backend/tests/test_cloud_mode.py` (`34 passed, 1 warning`).
