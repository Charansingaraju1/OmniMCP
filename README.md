<div align="center">

# OmniMCP

**Everything connected. One gateway.**

A local-first, zero-cost, multi-account Model Context Protocol (MCP) gateway and visual connection hub.<br/>
Connect your AI assistant **once**, then manage all your accounts, official APIs, and external MCP servers from a single desktop-style dashboard.

![Version](https://img.shields.io/badge/version-0.11.0-657D60)
![Budget](https://img.shields.io/badge/hosting%20cost-%E2%82%B90%20local--first-2f6f44)
![Python](https://img.shields.io/badge/backend-FastAPI%20%2B%20MCP%20SDK-30372E)
![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript%20%2B%20Vite-A52D2D)
![Security](https://img.shields.io/badge/secrets-OS%20Credential%20Manager-171313)

</div>

---

## What Is OmniMCP?

Most people juggle **multiple digital identities** — college email, personal Gmail, GitHub, Vercel, Cloudflare, YouTube channels, Zapier automations, Notion, Slack, Telegram, and custom MCP tools. Normally, connecting all of them to AI tools means editing messy JSON/TOML config files over and over for every single account and every AI client.

**OmniMCP** *(previously named RelayVault)* sits in the middle as **one centralized local gateway**:

- **For AI clients** (Google Antigravity, Claude Code, Claude Desktop, OpenAI Codex), OmniMCP is **one MCP server**.
- **For your apps & external MCPs** (Gmail, Drive, Sheets, Docs, Calendar, Tasks, GitHub, Vercel, Cloudflare, YouTube, Notion, Slack, Telegram, Zapier, custom MCPs), OmniMCP is **one isolated multi-account MCP client & API router**.
- **For you**, OmniMCP is **one visual dashboard** showing your real account emails, connection health, permissions, approvals, logs, and usage.

> **Core philosophy:** One MCP server. Multiple applications. Multiple accounts. One dashboard. **₹0 required hosting cost** — runs locally on your laptop with your own credentials stored in Windows Credential Manager.

---

## How OmniMCP Makes Life Easier

| Without OmniMCP | With OmniMCP |
| --- | --- |
| Edit 4 different AI config files every time you add a tool or account | Connect OmniMCP **once** with **1-Click Auto-Connect** (with automatic `.omnimcp.bak` backup) |
| One Gmail/GitHub account collides with another (personal vs college vs client) | Every account has its own unique `connection_id`, real email identity, isolated vault token, and permission mode |
| Paste raw API tokens into plaintext JSON files on disk | Tokens live strictly in **Windows Credential Manager** (never SQLite, never logs, never exposed to AI models) |
| Risk an AI accidentally sending emails, deleting DNS records, or redeploying prod | **Read-only by default**; mutating actions require a single-use SHA-256 **human approval** inside the dashboard |
| Paste nested `mcpServers` configs manually | **Quick Connect MCP** — paste any MCP URL or JSON snippet (or click a preset pill) and connect in seconds |
| No visibility into which tool ran on which account | Interactive **4-column node map**, searchable **Activity Logs**, and real recorded **Usage** counts |

### Everyday Examples
- **College & Career:** Search placement emails and resume attachments in your college Gmail, read notes in Drive/Docs, track deadlines in Calendar/Tasks, and inspect portfolio repos on GitHub.
- **Software & Web Infrastructure:** Inspect GitHub branches, PRs, and Actions runs → check Vercel deployments and build logs (env var secret values stripped) → inspect Cloudflare DNS, Workers, and Pages status.
- **YouTube & Content Workflows (incl. Stickman):** Organize scripts in Google Docs/Drive, track episodes in Sheets, check YouTube analytics/comments, and prepare title/description/tag drafts locally using 0 API quota.
- **Affiliate Marketing & Business Automation:** Connect Zapier MCP endpoints and authorized reporting MCPs, search commission emails, and track **reported** vs **received** payouts in Sheets.
- **Optional Personal Finance:** Search transaction notification emails and summarize expenses in a spreadsheet — **never** asks for banking passwords, PINs, or OTPs.

---

## Architecture & Visual Nodes

### 1. System Hub Topology

```mermaid
flowchart LR
    subgraph CLIENTS["Compatible AI Clients (1 entry each)"]
        AG["Google Antigravity"]
        CC["Claude Code"]
        CD["Claude Desktop"]
        CX["OpenAI Codex"]
    end

    subgraph CORE["OmniMCP Local Gateway (127.0.0.1:8000)"]
        direction TB
        MCP_S["Upstream MCP Server\n(stdio + Streamable HTTP /mcp)"]
        API["FastAPI REST API + Dashboard UI\n(Dual Theme · 8 Pages)"]
        ROUTER["Tool Router\n(Explicit connection_id + JSON Schema)"]
        PERM["Permission Engine\n(Read-Only Default + Bound Approvals)"]
        VAULT[("Windows Credential Manager\n(OS Keyring Vault)")]
        DB[("SQLite WAL + Alembic\n(Non-secret Metadata Only)")]
        OAUTH["Google OAuth 2.0 PKCE\n+ Token Auto-Refresh"]
        MCPC["Downstream MCP Client\n(stdio + HTTPS Streamable HTTP)"]
    end

    subgraph TARGETS["Connected Accounts & Services"]
        direction TB
        GOOGLE["Google Workspace & YouTube\nGmail · Drive · Sheets · Docs · Calendar · Tasks · YouTube"]
        DEV["Dev & Cloud\nGitHub · Vercel · Cloudflare"]
        COMMS["Productivity & Comms\nNotion · Slack · Telegram"]
        EXT["External MCP Servers\nZapier · Official Remote MCPs · Custom MCPs"]
    end

    CLIENTS <-->|"MCP JSON-RPC\n(stdio preferred)"| MCP_S
    API <-->|"Loopback HTTP"| MCP_S
    MCP_S --> ROUTER
    API --> PERM
    ROUTER --> PERM
    ROUTER --> GOOGLE
    ROUTER --> DEV
    ROUTER --> COMMS
    ROUTER --> MCPC
    MCPC <--> EXT
    OAUTH --> VAULT
    ROUTER --> VAULT
    API --> DB
    PERM --> DB
```

### 2. Connection Map Node Flow (Inside the Dashboard)

The **Connections → Map View** visualizes every saved connection from left to right using real database records (draggable, zoomable, pan, fit-to-screen, collapse branches, and activity-tag filtering):

```mermaid
flowchart LR
    A1["Account Node\nstudent@example.edu\n(Real Email Identity)"]
    A2["Account Node\ncreator@example.com\n(Real Email Identity)"]

    B1["Gmail\nRead-only · 6 tools"]
    B2["GitHub\nApproval · 13 tools"]
    B3["Vercel\nRead-only · 9 tools"]
    B4["YouTube\nRead-only · 9 tools"]
    B5["Zapier MCP\nDynamic tools"]

    GW["OmniMCP Gateway\n127.0.0.1:8000/mcp\nIsolated Routing"]

    C1["Google Antigravity"]
    C2["Claude Code"]
    C3["Claude Desktop"]
    C4["OpenAI Codex"]

    A1 --> B1
    A1 --> B2
    A1 --> B3
    A2 --> B4
    A2 --> B5
    B1 --> GW
    B2 --> GW
    B3 --> GW
    B4 --> GW
    B5 --> GW
    GW -.-> C1
    GW -.-> C2
    GW -.-> C3
    GW -.-> C4
```

*Dashed AI client links reflect honest unverified session status until you connect that client. Activity tags (`Stickman`, `YouTube`, `Affiliate Marketing`, `Career`, `College`, `Personal Projects`, `Personal Finance`) filter nodes without replacing your real email identity.*

### 3. Security & Human Approval Flow

```mermaid
sequenceDiagram
    participant AI as AI Client
    participant GW as OmniMCP Gateway
    participant PE as Permission Engine
    participant UI as Human Dashboard
    participant API as Provider API / MCP

    AI->>GW: Call send_email / create_dns_record / redeploy_production
    GW->>PE: Validate schema, account ID, rate limit, risk level
    PE-->>GW: Blocked — ApprovalRequiredError (bound SHA-256 hash)
    GW-->>AI: Return approval request ID (AI cannot approve itself!)
    UI->>PE: Human reviews exact account + params and clicks Approve
    AI->>GW: Re-invoke same exact call with approval_id
    GW->>PE: Verify & consume single-use approval
    GW->>API: Execute using in-memory token from OS Vault
    API-->>GW: Response
    GW-->>AI: Wrapped untrusted-data envelope + redacted audit log
```

---

## How To Use OmniMCP

### Step 1: Start OmniMCP (Windows PowerShell)

**Requirements:** Python 3.12+ (`backend/.venv` already uses Python 3.13) and Node.js 20+ (only needed to rebuild the frontend).

```powershell
# Recommended: starts local backend + opens standalone app window (Edge/Chrome --app)
.\desktop\relayvault-ctl.ps1 -Action OpenDashboard

# Optional compact floating launcher widget (draggable, edge-snapping, status dot)
.\desktop\relayvault-ctl.ps1 -Action LaunchWidget

# Or start backend + Vite dev server separately
.\start.ps1
```

Dashboard URL: `http://127.0.0.1:8000` (single-port production bundle + REST API + `/mcp`).

### Step 2: Connect Your First MCP Server (Simple Way)

Open **MCP Servers → Quick Connect MCP**:
1. Click a preset pill (**GitHub MCP**, **Vercel MCP**, **Cloudflare MCP**, or **Zapier MCP**) **or** paste any remote MCP URL / `mcpServers` JSON snippet.
2. Add an optional Bearer token (saved strictly in Windows Credential Manager).
3. Click **Connect MCP** — OmniMCP discovers tools automatically.

*(For OAuth accounts, activity tags, custom `stdio` args, or picking an existing email account, click **Full wizard** or **Connections → Add Connection**.)*

### Step 3: Connect Your AI App Once (1-Click Auto-Connect)

Open **MCP Servers → Connect to AI (1-Click)**:
- Click **Auto-Connect** on **Google Antigravity**, **Claude Code**, **Claude Desktop**, or **OpenAI Codex**.
- Confirm the exact config path shown — OmniMCP saves a `.omnimcp.bak` backup, keeps all your existing MCP servers untouched, and adds `omnimcp` cleanly.
- Reload or restart your AI client. Every new account you add later appears automatically without touching the client config again.

*(Manual JSON/TOML copy snippets remain available under the collapsible **Manual copy config** section.)*

### Optional: Enable Browser Google OAuth

Copy `.env.example` to `.env` (never commit `.env`) and set:

```env
GOOGLE_CLIENT_ID=your-desktop-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/oauth/google/callback
```

Restart the backend, then click **Sign in with Google** inside **Connections → List View** (uses S256 PKCE + least-privilege read-only scopes + automatic refresh-token renewal).

---

## Integration Capability Matrix

All implemented native adapters and official MCP presets are **wired in code and verified with automated mock-transport tests** (`pytest` 40/40 passing). Live external calls await your own tokens/OAuth authorization.

| Provider | Auth Method | MCP or API | Supported Tools (read default; writes approval-gated) | Multi-Account | Cost / Limits | Status | Actual Test Result | Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gmail | Google OAuth 2.0 PKCE + refresh | Official REST API v1 | `get_profile`, `search_emails`, `list_unread_emails`, `read_email`, `list_attachments`, `send_email` (approval) | Yes | Free GCP quota | Implemented | Mock-transport pytest passed; live OAuth untested | Needs `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` |
| Google Drive | Google OAuth 2.0 PKCE + refresh | Official REST API v3 | `search_files`, `get_file_metadata`, `export_google_doc` | Yes | Free GCP quota | Implemented | Mock-transport pytest passed; live OAuth untested | Same GCP OAuth setup |
| Google Sheets | Google OAuth 2.0 PKCE + refresh | Official REST API v4 | `get_spreadsheet_metadata`, `read_range`, `append_row` (approval), `update_range` (approval) | Yes | Free GCP quota | Implemented | Discover/gate pytest passed; live OAuth untested | Same GCP OAuth setup |
| Google Docs | Google OAuth 2.0 PKCE + refresh | Official REST API v1 | `get_document`, `append_text` (approval) | Yes | Free GCP quota | Implemented | Mock-transport pytest passed; live OAuth untested | Same GCP OAuth setup |
| Google Calendar | Google OAuth 2.0 PKCE + refresh | Official REST API v3 | `list_events`, `create_event` (approval) | Yes | Free GCP quota | Implemented | Discover/gate pytest passed; live OAuth untested | Primary calendar only |
| Google Tasks | Google OAuth 2.0 PKCE + refresh | Official REST API v1 | `list_task_lists`, `list_tasks`, `create_task` (approval) | Yes | Free GCP quota | Implemented | Mock-transport pytest passed; live OAuth untested | Same GCP OAuth setup |
| GitHub REST API | Fine-grained PAT / OAuth | Official REST API | `get_authenticated_user`, `list_repositories`, `search_repositories`, `read_file`, `list_branches`, `list_commits`, `list_issues`, `list_pull_requests`, `list_workflow_runs`, `list_releases`, `create_issue`/`create_branch`/`create_pull_request` (approval) | Yes | Free 5,000 req/hr | Implemented | Mock-transport pytest passed; live PAT untested | Needs user PAT in vault |
| GitHub Official MCP | OAuth / PAT | Remote MCP (`https://api.githubcopilot.com/mcp/readonly`) | Dynamic discovery | Yes | GitHub limits apply | Preset ready | Preset endpoint tested; live auth untested | Requires GitHub auth |
| Vercel REST API | Access Token | Official REST API | `list_teams`, `list_projects`, `list_deployments`, `get_deployment_events`, `list_domains`, `get_domain_config`, `list_project_env_names` (names only), `redeploy_production`/`delete_deployment` (approval) | Yes | Hobby free-tier limits | Implemented | Mock-transport + secret-stripping pytest passed | Secret env values intentionally withheld |
| Vercel Official MCP | OAuth 2.0 | Remote MCP (`https://mcp.vercel.com`) | Dynamic discovery | Yes | Vercel plan quotas | Preset ready | Preset endpoint tested; live OAuth untested | Needs browser OAuth (not bare token yet) |
| Cloudflare REST API | Scoped API Token | Official REST API v4 | `list_accounts`, `list_zones`, `list_dns_records`, `list_workers`, `list_pages_projects`, `list_pages_deployments`, `create_dns_record`/`delete_dns_record` (approval) | Yes | Free/student limits | Implemented | Mock-transport pytest passed; live token untested | No billable resource creation |
| Cloudflare Official API MCP | OAuth / API Token | Remote MCP (`https://mcp.cloudflare.com/mcp`) | Dynamic discovery (`search`, `execute`, `docs`, `whoami`) | Yes | Free/student limits | Preset ready | Preset endpoint tested; live auth untested | Requires Cloudflare auth |
| YouTube Data & Analytics | Google OAuth 2.0 PKCE + refresh | Official API v3 + Analytics v2 | `get_channel_info`, `list_videos`, `get_video_metadata`, `list_playlists`, `list_comments`, `get_analytics_report`, `prepare_video_metadata` (0-quota draft), `update_video_metadata`/`post_comment` (approval) | Yes | 10,000 units/day free | Implemented | Mock-transport + draft prep pytest passed | No fake engagement/spam |
| Notion | Internal Integration Token | Official REST API | `search_pages`, `list_users` | Yes | Free ~3 req/sec | Implemented | Mock-transport pytest passed | Pages must be shared with integration |
| Slack | Bot/User Token | Official Web API | `list_channels`, `read_messages`, `post_message` (approval) | Yes | Tier limits apply | Implemented | Mock-transport pytest passed | Workspace app approval required |
| Telegram Bot | BotFather Token | Official Bot API | `get_me`, `get_updates`, `send_message` (approval) | Yes | Free rate limits | Implemented | Mock-transport pytest passed | Bot sees messages sent to it only |
| Zapier MCP | Remote endpoint auth | External MCP (`stdio` / `streamable_http`) | Dynamic discovery | Yes | Zapier plan task limits | Working MCP | Mock stdio MCP tested; live Zapier untested | Respects plan limits |
| Custom MCP Server | Custom / env refs | External MCP (`stdio` / `streamable_http`) | Dynamic discovery + JSON import | Yes | Server-dependent | Working MCP | Mock stdio + HTTP MCP tested | Local commands need explicit approval |
| Outlook / OneDrive / Discord / LinkedIn / Obsidian | — | — | Planned / manual handoff | — | — | Planned | Not implemented | Shown honestly as planned |

---

## Dashboard Pages & Dual Themes

**8-Page Account-Centric Sidebar** *(no standalone `Workspaces` tab — legacy DB rows remain intact internally)*:
`Overview` · `Connections` *(4-col Map View, Tabbed List View, Grid, Workflow Packs)* · `MCP Servers` *(Quick Connect + 1-Click Auto-Connect)* · `Available Tools` · `Permissions` · `Activity Logs` · `Usage` · `Settings`

**Two Polished Themes (zero purple):**
- **Natural Pastel Light:** `#F7F5EF` warm ivory, `#EEECE4` sidebar, `#657D60` muted olive, `#D8A99B` soft clay.
- **Crimson Spotlight Dark:** `#090909` deep black, `#171313` elevated surface, `#351B19` burgundy, `#A52D2D` crimson / `#D84A40` ember spotlight (kept visually distinct from destructive danger controls).
- 3-way switcher in the title bar: **Light / Dark / System**.

---

## Repository Structure

```text
OmniMCP/
├── backend/
│   ├── app/
│   │   ├── api/routes.py              # REST API, Quick Connect, 1-click install, OAuth, workflows
│   │   ├── core/                      # Config, errors, rate limits, redaction, SSRF/shell security
│   │   ├── db/                        # SQLAlchemy models, SQLite WAL init lock, Alembic migrations
│   │   ├── providers/                 # Base interface + real Google/GitHub/Vercel/Cloudflare/YouTube adapters
│   │   └── services/                  # MCP server/client, OAuth PKCE+refresh, permissions, vault, workflows
│   ├── mock_mcp_servers/              # Runnable stdio & Streamable HTTP test servers
│   ├── tests/                         # 40 automated pytest tests (unit, security, MCP protocol, cloud mode)
│   └── alembic/                       # Database schema migrations (0001 -> 0002)
├── frontend/
│   └── src/
│       ├── components/                # AppShell, 4-col ConnectionMap, AccountListView, AddConnectionModal
│       ├── pages/                     # 8 dashboard pages
│       └── __tests__/                 # Vitest + Testing Library UI suite
├── desktop/                           # Floating launcher widget (tkinter) + Windows control script
├── src-tauri/                         # Uncompiled Tauri 2 desktop scaffold (awaiting Rust + PyInstaller)
├── ARCHITECTURE.md                    # System design & SDK decisions
├── SECURITY.md                        # Threat model & Never Rules
├── ROADMAP.md                         # Milestones & pending gates
├── PROGRESS.md                        # Latest verified status
└── CHANGELOG.md                       # Version history
```

---

## Verification Commands

```powershell
# Backend (from backend/)
.\.venv\Scripts\python.exe -m ruff check app tests ..\desktop\floating_launcher.py
.\.venv\Scripts\python.exe -m mypy app
.\.venv\Scripts\python.exe -m pytest -v --tb=short

# Frontend (from frontend/)
npx tsc --noEmit
npx vitest run
npx vite build
```

---

## Security & Honest Limitations

- **Never stored in SQLite or Git:** tokens, OAuth client secrets, passwords, OTPs, banking PINs. Every commit should pass secret hygiene checks (`.gitignore` excludes `.env`, `data/`, `*.db`, `*.bak`, `*.pid`).
- **No silent actions:** no `approve_action` MCP tool exists; AI clients cannot approve their own writes, and matching emails are never auto-merged across providers.
- **Not yet verified against live accounts:** Google OAuth, GitHub/Vercel/Cloudflare/YouTube/Zapier live calls await real user tokens/consent; `src-tauri/` Windows NSIS/MSI packaging awaits `rustup` + `pyinstaller`.
- **Legacy compatibility:** Internal filenames (`backend/data/relayvault.db`) and Windows Credential Manager service name (`"RelayVault"`) stay intact so existing local setups upgrade cleanly without losing data.

See [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [ROADMAP.md](ROADMAP.md), and [DESKTOP.md](DESKTOP.md) for deep dives.
