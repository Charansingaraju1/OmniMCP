# OmniMCP Roadmap

- [x] **Foundation & Security Core** *(verified via automated tests)*
  - FastAPI, SQLite WAL + Alembic `0001`/`0002`, Windows Credential Manager vault, dual-role MCP gateway, bound human approvals, SSRF/shell/CSRF guards, `desktop/floating_launcher.py`, `desktop/relayvault-ctl.ps1`.
- [x] **OmniMCP Rebrand, Dual Theme & 8-Page UI** *(0.11.0)*
  - **Natural Pastel Light** & **Crimson Spotlight Dark** themes + 3-way `Light / Dark / System` title-bar switcher.
  - 8-page sidebar (no visible `Workspaces` tab; legacy DB rows intact), 4-column Connection Map (`Account → Apps & MCP → OmniMCP → AI Clients`), 12-category searchable directory, optional `activity_tags`, `Workflow Packs`.
- [x] **Milestone 1 — Google Ecosystem Code & Refresh** *(mock-transport verified; awaiting live OAuth approval)*
  - OAuth 2.0 PKCE + `refresh_google_token()` auto-renewal across Gmail, Drive, Sheets, Docs, Calendar, Tasks.
- [x] **Milestone 2 — GitHub, Vercel & Cloudflare Code + Official MCP Presets** *(mock-transport verified; awaiting live tokens)*
  - Expanded GitHub REST adapter, Vercel REST adapter (env values stripped), Cloudflare REST adapter, plus official remote MCP presets (`github_mcp`, `vercel_mcp`, `cloudflare_mcp`).
- [x] **Milestone 3 — YouTube, Zapier & Affiliate Marketing** *(mock-transport verified; awaiting live auth)*
  - YouTube Data & Analytics adapter (draft-only local prep + approval-gated updates), Zapier MCP preset/quota notes, Affiliate tracking workflow template (reported vs received).
- [x] **Milestone 4 — Configurable Activity Workflows** *(verified)*
  - `GET /api/workflows` + UI Workflow Packs for Stickman, YouTube, Affiliate Marketing, Career & Placements, College Projects, Software & Deployments, and optional Personal Finance (with manual handoffs & safety guardrails).
- [ ] **Milestone 5 — Live Multi-Client Verification** *(awaiting explicit user approval)*
  - Real OAuth/PAT authorization for 2+ Gmail accounts, GitHub, Vercel, Cloudflare, YouTube, Zapier.
  - Live end-to-end tool calls verified from Google Antigravity, Claude Code, Claude Desktop, and OpenAI Codex.
- [ ] **Milestone 6 — Tauri 2 Windows Packaging & Distribution** *(blocked on `rustup` + `pyinstaller` approval)*
  - Compile `src-tauri/` into NSIS/MSI installer, verify clean upgrade preserving user data, publish docs/website only after explicit approval.
