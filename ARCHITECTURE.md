# OmniMCP Architecture

*(Previously named RelayVault — internal filenames `relayvault.db` and keyring service `"RelayVault"` remain backward-compatible.)*

## 1. High-Level Overview

OmniMCP sits between **upstream AI clients** (**Google Antigravity**, **Claude Code**, **Claude Desktop**, **OpenAI Codex**) and **downstream accounts/tools** (official native REST APIs and external MCP servers).

```mermaid
flowchart LR
    AI["Upstream AI Clients (Antigravity, Claude Code, Claude Desktop, Codex)"]
    DASH["React Dashboard (Vite + Tailwind, Dual Theme)"]
    subgraph RV["OmniMCP Core (Python + FastAPI)"]
        MCP_S["MCP Server (stdio & Streamable HTTP)"]
        API["REST API (127.0.0.1:8000)"]
        ROUTER["Tool Router & Schema Validator"]
        PERM["Permission Engine & Approval Gate"]
        DISC["Tool Discovery & Namespacing"]
        REG["Provider / Connection / Activity Tags"]
        VAULT["Credential Vault (Windows Credential Manager)"]
        OAUTH["OAuth 2.0 PKCE + Token Auto-Refresh"]
        WF["Workflow Templates (Stickman, Career, College, Finance...)"]
        MCPC["MCP Client Manager"]
        DB[("SQLite WAL + Alembic")]
    end
    NAT["Native Adapters (Google Suite, GitHub, Vercel, Cloudflare, YouTube, Notion, Slack, Telegram)"]
    EXT["Official & Custom MCP Servers (GitHub, Vercel, Cloudflare, Zapier, Custom)"]

    AI <-->|"MCP JSON-RPC"| MCP_S
    DASH <-->|"HTTP JSON (loopback)"| API
    MCP_S --> ROUTER
    API --> REG
    API --> PERM
    API --> WF
    ROUTER --> PERM
    ROUTER --> NAT
    ROUTER --> MCPC
    NAT --> OAUTH
    OAUTH --> VAULT
    NAT --> VAULT
    REG --> DB
    PERM --> DB
```

## 2. Universal Integration Priority Order

1. Official provider MCP server presets (`github_mcp`, `vercel_mcp`, `cloudflare_mcp`).
2. Official provider REST API adapters with least-privilege scopes (`real_adapters.py`, `real_adapters_ext.py`).
3. Trusted compatible MCP integrations (`zapier_mcp`, `affiliate_reporting_mcp`).
4. User-authorized custom MCP import (`custom_mcp` JSON / `stdio` / HTTPS `streamable_http`).

## 3. Core Modules (`backend/app/`)

| Module | Responsibility |
| --- | --- |
| `providers/real_adapters.py` | GitHub (expanded), Telegram, Notion, Slack, Gmail (unread + attachments), Google Drive (metadata + doc export), Google Sheets (metadata + update), Google Calendar (list + create), plus `_require_google_token()` auto-refresh helper. |
| `providers/real_adapters_ext.py` | Google Docs, Google Tasks, Vercel (env var secret values stripped), Cloudflare, YouTube Data & Analytics (draft-only local prep + approval-gated writes). |
| `providers/registry_loader.py` | 12-category `PROVIDER_CATALOG` with honest statuses + `OFFICIAL_MCP_PRESETS`. |
| `services/oauth_manager.py` | Google OAuth 2.0 S256 PKCE loopback flow + `refresh_google_token()` with least-privilege read-only defaults. |
| `services/workflows.py` | `ACTIVITY_TAGS` + honest `WORKFLOW_TEMPLATES` mapped to connected providers and tagged connections (never replaces email identity). |
| `services/config_manager.py` | Secret-free configs for **Antigravity** (JSON), **Claude Code** (JSON), **Claude Desktop** (JSON), and **OpenAI Codex** (TOML). |
| `services/connection_registry.py` | Isolated multi-account lifecycle + `config_json.activity_tags` non-destructive storage. |
| `services/credential_vault.py` | `WinVaultKeyring` (local) / `EncryptedDatabaseVault` (optional cloud) / `InMemoryVault` (tests). |
| `services/permission_engine.py` | Default read-only posture + single-use SHA-256 parameter-bound human approvals (no `approve_action` MCP tool). |
| `services/mcp_server.py` | Upstream `OmniMCP` MCP Server (`stdio` + `/mcp` Streamable HTTP) exposing dynamic namespaced tools + fallback discovery/invoke. |
| `services/desktop_service.py` & `lifecycle.py` | Persisted window/launcher prefs (`map_node_positions`, `close_to_background`), PID lockfile, port-conflict detection. |

## 4. MCP SDK Version Decision

- Pins `mcp>=1.26,<2` for mature stateful `2025-11-25` spec compatibility across Antigravity, Claude Desktop, Claude Code, Codex, and Zapier MCP.

## 5. Non-Destructive Account Organization

- The legacy `workspaces` SQLite table remains intact so zero existing foreign keys break.
- The visible UI uses **8 pages** (no standalone `Workspaces` tab). Activity labels (`Stickman`, `YouTube`, `Affiliate Marketing`, `Career`, `College`, `Personal Projects`, `Personal Finance`) live inside `config_json.activity_tags` and never replace the authenticated email address.
