# OmniMCP Progress Log

## Status: `0.11.0` — Universal 12-Category Integration Hub + Dual-Theme 8-Page UI

- **Date:** 2026-12-26
- **Environment:** Windows, Python 3.13.17 (`backend/.venv`), Node v24.22.1, WebView2 `159.0.4402.72`, MSVC `VS 18 BuildTools`, `tkinter 8.6`
- **Live URL:** `http://127.0.0.1:8000` (local-first, ₹0 hosting; demo DB purged earlier & preserved as `backend/data/relayvault.db.demo_backup`)

### Completed in `0.11.0`
- **Rebrand & Dual Theme Restored:** `RelayVault` → `OmniMCP` (`Everything connected. One gateway.`), **Natural Pastel Light** (`#F7F5EF` / `#657D60`) + **Crimson Spotlight Dark** (`#090909` / `#171313` / `#A52D2D` / `#D84A40`), 3-way `Light / Dark / System` title-bar switcher, adaptive `RelayNetCanvas` mesh, `8`-page sidebar (no visible `Workspaces` tab; legacy `workspaces` DB table retained).
- **12-Category Directory & Official MCP Presets:** `registry_loader.py` covers all 12 categories with honest statuses and presets for `github_mcp`, `vercel_mcp`, `cloudflare_mcp`, `zapier_mcp`, `custom_mcp` (`GET /api/mcp/presets`).
- **Milestone 1 (Google + Auto-Refresh):** Added `refresh_google_token()` + `_require_google_token()`, expanded Gmail (`list_unread_emails`, `list_attachments`), Drive (`get_file_metadata`, `export_google_doc`), Sheets (`get_spreadsheet_metadata`, `update_range`), Calendar (`create_event`), added `RealGoogleDocsAdapter` & `RealGoogleTasksAdapter`, and wired "Sign in with Google" buttons.
- **Milestone 2 (GitHub + Vercel + Cloudflare):** Expanded `RealGitHubAdapter` (`search_repositories`, `read_file`, `list_branches`, `list_commits`, `list_pull_requests`, `list_workflow_runs`, `list_releases`, approval-gated `create_branch`/`create_pull_request`). Added `RealVercelAdapter` (env var secret values stripped!) and `RealCloudflareAdapter` (approval-gated DNS changes).
- **Milestone 3 (YouTube + Affiliate + Zapier):** Added `RealYouTubeAdapter` (read + analytics + 0-quota local metadata prep + approval-gated metadata/comment updates). Added Affiliate Marketing configurable MCP/Gmail/Sheets guidance (reported vs received).
- **Milestone 4 (Activity Tags & Workflow Packs):** Added non-destructive `config_json.activity_tags` support (`Stickman`, `YouTube`, `Affiliate Marketing`, `Career`, `College`, `Personal Projects`, `Personal Finance`), `GET /api/workflows`, activity tag filter & collapsible `Workflow Packs` in `ConnectionsPage`, and 4-column `ConnectionMap` (`Account → Apps & MCP → OmniMCP → AI Clients`).
- **Milestone 5 (Multi-Client Configs):** `ConfigurationManager` & `MCP Servers → Connect to AI` now generate secret-free configs for **Google Antigravity**, **Claude Code**, **Claude Desktop**, and **OpenAI Codex** (TOML).
- **Path-Injection Fix:** Percent-encoded dynamic URL path segments across `real_adapters.py` and `real_adapters_ext.py`.
- **No Stickman Folder Found:** Checked `D:\projects` top-level; no `Stickman` directory exists, so Stickman workflow uses configurable provider tags and manual handoffs.

### Gated / Awaiting User Approval
1. **Live Account Authorization:** Google OAuth `.env` credentials (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`), GitHub PAT, Vercel token, Cloudflare API token, YouTube OAuth, Zapier MCP endpoint.
2. **Global AI Client Config Edits:** `~/.gemini/config/mcp_config.json`, `~/.claude.json`, `%APPDATA%\Claude\claude_desktop_config.json`, `~/.codex/config.toml` are intentionally NOT modified automatically.
3. **Tauri 2 Windows Installer:** Install `rustup` + `pyinstaller` (requires approval) to build NSIS/MSI installer.
4. **Live Visual Screenshot Check:** Built-in browser subagent was detached in earlier turns; latest bundle verified via `tsc`, `vitest`, `vite build`, and live HTTP checks.
