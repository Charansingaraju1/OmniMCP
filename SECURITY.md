# OmniMCP Security Model

*(Previously named RelayVault.)*

## 1. Security Posture

OmniMCP manages personal, academic, content-creation, infrastructure, and optional financial workflows across independent accounts. Every safeguard is enforced in backend code — never delegated to AI prompts.

## 2. Implemented Controls

| Threat | Control |
| --- | --- |
| Plaintext tokens in SQLite or Git | SQLite persists only `credential_ref` pointers. Secrets live in Windows Credential Manager (`WinVaultKeyring`). Synthetic `synthetic-mock-*` markers are rejected by real API adapters. |
| Vercel env var secret exposure | `RealVercelAdapter.list_project_env_names` explicitly strips `value` and returns only `key`, `target`, `type`, and `id`. |
| URL path injection in API adapters | Dynamic path segments (`owner`, `repo`, `message_id`, `file_id`, `spreadsheet_id`, `document_id`, `deployment_id`, `zone_id`, `account_id`) are percent-encoded via `urllib.parse.quote(..., safe="")`. |
| Token expiration / revocation | Google OAuth 2.0 PKCE uses `access_type=offline`, S256 challenge, and auto-refresh via `refresh_google_token()` saving refreshed tokens back to the vault. Revoked refresh tokens raise `AuthExpiredError` without touching other accounts. |
| Unauthorized mutating / billable actions | Read-only default on new connections. All writes/sends/deploys/DNS edits/deletions/YouTube metadata or comment updates declare `requires_approval=True` and need single-use SHA-256 parameter-bound human approvals. No `approve_action` MCP tool exists. |
| Credential leakage in logs/outputs | `core/redaction.py` strips Bearer tokens, key prefixes, passwords, and sensitive dict fields from logs, responses, and MCP tool outputs. |
| Indirect prompt injection | External tool responses are wrapped in `trust_boundary: "untrusted_external_data"`. |
| Arbitrary local command execution | Local `stdio` MCP servers require `user_approved_command=True`, reject shell interpreters, block shell metacharacters, and warn on package runners (`npx`, `uvx`). |
| SSRF / TLS downgrade | Remote MCP endpoints require HTTPS (loopback HTTP allowed), block metadata/link-local IPs, and always keep `verify=True`. |
| CSRF / DNS rebinding / accidental quit | Localhost binding, `Host` and `Origin` allowlists, and guarded `POST /api/desktop/shutdown` (`X-OmniMCP-Confirm-Quit: true` or legacy `X-RelayVault-Confirm-Quit: true`). |
| Account ambiguity | `ToolRouter` refuses to guess silently when multiple accounts share a provider/tool without an explicit `connection_id`. |

## 3. Never Rules

OmniMCP will **never**:
- Store passwords, OTPs, or banking PINs, or initiate financial transactions.
- Scrape affiliate dashboards, LinkedIn, or unauthorized private sites.
- Implement YouTube spam, fake views, fake subscribers, or auto-publishing.
- Auto-apply to jobs or send bulk recruiter messages.
- Auto-enable paid cloud plans, billing, or developer-funded shared keys.
- Auto-edit global AI client configs (`~/.gemini/config/mcp_config.json`, `~/.claude.json`, `%APPDATA%\Claude\claude_desktop_config.json`, `~/.codex/config.toml`) without explicit approval.
- Merge separate provider accounts solely because their email addresses match.
