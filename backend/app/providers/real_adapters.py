"""Real official API adapters reading tokens strictly from RelayVault's Credential Vault.

Security invariants:
- TLS verification is always enabled (verify=True).
- Credentials are read in memory from CredentialVault only — never logged or returned.
- Missing credentials honestly report auth_state='pending' / status='warning'.
- Mutating tools (send_email, create_issue, send_message, post_message, append_row)
  declare requires_approval=True so PermissionEngine blocks them until human approval.
"""

from __future__ import annotations

import base64
import time
from email.message import EmailMessage
from typing import Any
from urllib.parse import quote

import httpx

from app.core.errors import AuthExpiredError, DownstreamError, ValidationError
from app.providers.base import HealthCheckResult, NativeProviderAdapter, ToolDefinition
from app.services.credential_vault import build_credential_ref, get_vault
from app.services.oauth_manager import OAuthManager


def _path_seg(val: Any) -> str:
    return quote(str(val).strip(), safe="")


def _extract_token(connection_id: str) -> str | None:
    payload = get_vault().get(build_credential_ref(connection_id))
    if not isinstance(payload, dict):
        return None
    for key in ("access_token", "secret", "token", "api_key"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            # Never pass synthetic placeholder markers to real APIs.
            if val.startswith("synthetic-mock-"):
                return None
            return val.strip()
    return None


async def _require_google_token(connection_id: str, label: str) -> str:
    """Return a valid Google OAuth token, auto-refreshing via refresh_token when expired."""
    ref = build_credential_ref(connection_id)
    payload = get_vault().get(ref)
    if not isinstance(payload, dict):
        raise AuthExpiredError(
            f"No real credential stored for {label}. Sign in with Google or paste a token in Connections."
        )
    token = _extract_token(connection_id)
    refresh_token = payload.get("refresh_token")
    expires_at = payload.get("expires_at")
    is_expiring = isinstance(expires_at, (int, float)) and time.time() >= (float(expires_at) - 60.0)
    if (not token or is_expiring) and isinstance(refresh_token, str) and refresh_token.strip():
        refreshed = await OAuthManager().refresh_google_token(refresh_token.strip())
        merged = {**payload, **refreshed, "refresh_token": refreshed.get("refresh_token", refresh_token)}
        get_vault().put(ref, merged)
        new_tok = merged.get("access_token")
        if isinstance(new_tok, str) and new_tok.strip():
            return new_tok.strip()
    if not token:
        raise AuthExpiredError(
            f"No real credential stored for {label}. Open Connections → Credentials / Token to save one."
        )
    return token


def _require_token(connection_id: str, label: str) -> str:
    token = _extract_token(connection_id)
    if not token:
        raise AuthExpiredError(
            f"No real credential stored for {label}. Open Connections → Credentials / Token to save one."
        )
    return token


async def _http_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=20.0, verify=True) as client:
            resp = await client.request(
                method, url, headers=headers, params=params, json=json_body
            )
    except httpx.HTTPError as exc:
        raise DownstreamError(f"Network error contacting provider API: {type(exc).__name__}") from exc

    if resp.status_code == 401:
        raise AuthExpiredError("Provider rejected credentials (HTTP 401). Update token or reconnect.")
    if resp.status_code >= 400:
        raise DownstreamError(f"Provider API returned HTTP {resp.status_code}: {resp.text[:240]}")

    try:
        data = resp.json()
    except ValueError:
        return {"status": resp.status_code, "text": resp.text[:400]}
    return data if isinstance(data, dict) else {"items": data}


def _missing_token_health(label: str) -> HealthCheckResult:
    return HealthCheckResult(
        healthy=False,
        auth_state="pending",
        status="warning",
        message=f"No credential stored yet. Add your {label} to activate.",
    )


class RealGitHubAdapter(NativeProviderAdapter):
    provider_id = "github"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="get_authenticated_user",
                description="Fetch the authenticated GitHub user profile.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_repositories",
                description="List repositories accessible to this GitHub account.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "per_page": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="search_repositories",
                description="Search GitHub repositories using GitHub search syntax.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "per_page": {"type": "integer", "minimum": 1, "maximum": 30, "default": 15},
                    },
                    "required": ["query"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="read_file",
                description="Read a text file from a GitHub repository (decoded UTF-8 preview).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "path": {"type": "string"},
                        "ref": {"type": "string", "default": ""},
                    },
                    "required": ["owner", "repo", "path"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_branches",
                description="List branches in a GitHub repository.",
                input_schema={
                    "type": "object",
                    "properties": {"owner": {"type": "string"}, "repo": {"type": "string"}},
                    "required": ["owner", "repo"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_commits",
                description="Inspect recent commit history for a GitHub repository.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "per_page": {"type": "integer", "minimum": 1, "maximum": 30, "default": 15},
                    },
                    "required": ["owner", "repo"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_issues",
                description="List open issues for a GitHub repository.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                    },
                    "required": ["owner", "repo"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_pull_requests",
                description="List pull requests for a GitHub repository.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
                    },
                    "required": ["owner", "repo"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_workflow_runs",
                description="Inspect recent GitHub Actions workflow runs and status.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "per_page": {"type": "integer", "minimum": 1, "maximum": 20, "default": 10},
                    },
                    "required": ["owner", "repo"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_releases",
                description="List releases for a GitHub repository.",
                input_schema={
                    "type": "object",
                    "properties": {"owner": {"type": "string"}, "repo": {"type": "string"}},
                    "required": ["owner", "repo"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="create_issue",
                description="Create a GitHub issue (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "title": {"type": "string"},
                        "body": {"type": "string", "default": ""},
                    },
                    "required": ["owner", "repo", "title"],
                },
                risk_level="write",
                requires_approval=True,
            ),
            ToolDefinition(
                raw_name="create_branch",
                description="Create a new Git branch from a commit SHA (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "branch": {"type": "string"},
                        "sha": {"type": "string"},
                    },
                    "required": ["owner", "repo", "branch", "sha"],
                },
                risk_level="write",
                requires_approval=True,
            ),
            ToolDefinition(
                raw_name="create_pull_request",
                description="Open a pull request in a GitHub repository (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "title": {"type": "string"},
                        "head": {"type": "string"},
                        "base": {"type": "string"},
                        "body": {"type": "string", "default": ""},
                    },
                    "required": ["owner", "repo", "title", "head", "base"],
                },
                risk_level="write",
                requires_approval=True,
            ),
        ]

    def _headers(self, token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("GitHub Personal Access Token")
        try:
            me = await _http_json("GET", "https://api.github.com/user", headers=self._headers(token))
            login = str(me.get("login", account_alias))
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected to GitHub as @{login}.",
            )
        except AuthExpiredError as exc:
            return HealthCheckResult(healthy=False, auth_state="expired", status="expired", message=exc.message)
        except DownstreamError as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = _require_token(connection_id, "GitHub")
        hdrs = self._headers(token)
        if tool_name == "get_authenticated_user":
            return await _http_json("GET", "https://api.github.com/user", headers=hdrs)
        if tool_name == "list_repositories":
            per_page = int(arguments.get("per_page", 20))
            data = await _http_json(
                "GET",
                "https://api.github.com/user/repos",
                headers=hdrs,
                params={"per_page": per_page, "sort": "updated"},
            )
            items = data.get("items", []) if isinstance(data.get("items"), list) else []
            return {
                "repositories": [
                    {
                        "full_name": r.get("full_name"),
                        "private": r.get("private"),
                        "html_url": r.get("html_url"),
                        "description": r.get("description"),
                    }
                    for r in items
                    if isinstance(r, dict)
                ]
            }
        if tool_name == "search_repositories":
            return await _http_json(
                "GET",
                "https://api.github.com/search/repositories",
                headers=hdrs,
                params={"q": str(arguments["query"]), "per_page": int(arguments.get("per_page", 15))},
            )
        if tool_name == "read_file":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            file_path = quote(str(arguments["path"]).lstrip("/"), safe="/")
            params: dict[str, Any] = {}
            if arguments.get("ref"):
                params["ref"] = str(arguments["ref"])
            data = await _http_json(
                "GET",
                f"https://api.github.com/repos/{owner}/{repo}/contents/{file_path}",
                headers=hdrs,
                params=params,
            )
            encoded = data.get("content")
            if isinstance(encoded, str) and data.get("encoding") == "base64":
                decoded = base64.b64decode(encoded).decode("utf-8", errors="replace")
                return {
                    "path": data.get("path"),
                    "sha": data.get("sha"),
                    "size": data.get("size"),
                    "text": decoded[:16000],
                }
            return data
        if tool_name == "list_branches":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json("GET", f"https://api.github.com/repos/{owner}/{repo}/branches", headers=hdrs)
        if tool_name == "list_commits":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "GET",
                f"https://api.github.com/repos/{owner}/{repo}/commits",
                headers=hdrs,
                params={"per_page": int(arguments.get("per_page", 15))},
            )
        if tool_name == "list_issues":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "GET", f"https://api.github.com/repos/{owner}/{repo}/issues", headers=hdrs, params={"per_page": 20}
            )
        if tool_name == "list_pull_requests":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "GET",
                f"https://api.github.com/repos/{owner}/{repo}/pulls",
                headers=hdrs,
                params={"state": str(arguments.get("state", "open")), "per_page": 20},
            )
        if tool_name == "list_workflow_runs":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "GET",
                f"https://api.github.com/repos/{owner}/{repo}/actions/runs",
                headers=hdrs,
                params={"per_page": int(arguments.get("per_page", 10))},
            )
        if tool_name == "list_releases":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "GET", f"https://api.github.com/repos/{owner}/{repo}/releases", headers=hdrs, params={"per_page": 15}
            )
        if tool_name == "create_issue":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "POST",
                f"https://api.github.com/repos/{owner}/{repo}/issues",
                headers=hdrs,
                json_body={"title": str(arguments["title"]), "body": str(arguments.get("body", ""))},
            )
        if tool_name == "create_branch":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "POST",
                f"https://api.github.com/repos/{owner}/{repo}/git/refs",
                headers=hdrs,
                json_body={"ref": f"refs/heads/{str(arguments['branch']).lstrip('/')}", "sha": str(arguments["sha"])},
            )
        if tool_name == "create_pull_request":
            owner, repo = _path_seg(arguments["owner"]), _path_seg(arguments["repo"])
            return await _http_json(
                "POST",
                f"https://api.github.com/repos/{owner}/{repo}/pulls",
                headers=hdrs,
                json_body={
                    "title": str(arguments["title"]),
                    "head": str(arguments["head"]),
                    "base": str(arguments["base"]),
                    "body": str(arguments.get("body", "")),
                },
            )
        raise ValidationError(f"Unknown GitHub tool '{tool_name}'.")


class RealTelegramAdapter(NativeProviderAdapter):
    provider_id = "telegram"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="get_me",
                description="Verify the connected Telegram bot profile.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="get_updates",
                description="Read recent incoming updates/messages sent to this bot.",
                input_schema={
                    "type": "object",
                    "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}},
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="send_message",
                description="Send a Telegram message via this bot (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {"chat_id": {"type": "string"}, "text": {"type": "string"}},
                    "required": ["chat_id", "text"],
                },
                risk_level="sensitive",
                requires_approval=True,
            ),
        ]

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Telegram Bot Token (from @BotFather)")
        try:
            res = await _http_json("GET", f"https://api.telegram.org/bot{token}/getMe")
            uname = res.get("result", {}).get("username", account_alias) if isinstance(res.get("result"), dict) else account_alias
            return HealthCheckResult(
                healthy=bool(res.get("ok")),
                auth_state="authorized" if res.get("ok") else "error",
                status="healthy" if res.get("ok") else "error",
                message=f"Connected to Telegram bot @{uname}." if res.get("ok") else "Telegram API rejected token.",
            )
        except (AuthExpiredError, DownstreamError) as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = _require_token(connection_id, "Telegram")
        base = f"https://api.telegram.org/bot{token}"
        if tool_name == "get_me":
            return await _http_json("GET", f"{base}/getMe")
        if tool_name == "get_updates":
            return await _http_json("GET", f"{base}/getUpdates", params={"limit": int(arguments.get("limit", 20))})
        if tool_name == "send_message":
            return await _http_json(
                "POST", f"{base}/sendMessage", json_body={"chat_id": arguments["chat_id"], "text": arguments["text"]}
            )
        raise ValidationError(f"Unknown Telegram tool '{tool_name}'.")


class RealNotionAdapter(NativeProviderAdapter):
    provider_id = "notion"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="search_pages",
                description="Search Notion pages and databases shared with this integration.",
                input_schema={
                    "type": "object",
                    "properties": {"query": {"type": "string", "default": ""}},
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_users",
                description="List users visible to this Notion integration.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
        ]

    def _headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28"}

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Notion Internal Integration Token")
        try:
            me = await _http_json("GET", "https://api.notion.com/v1/users/me", headers=self._headers(token))
            name = str(me.get("name", account_alias))
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected to Notion integration '{name}'.",
            )
        except AuthExpiredError as exc:
            return HealthCheckResult(healthy=False, auth_state="expired", status="expired", message=exc.message)
        except DownstreamError as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = _require_token(connection_id, "Notion")
        hdrs = self._headers(token)
        if tool_name == "search_pages":
            body: dict[str, Any] = {"page_size": 20}
            if arguments.get("query"):
                body["query"] = str(arguments["query"])
            return await _http_json("POST", "https://api.notion.com/v1/search", headers=hdrs, json_body=body)
        if tool_name == "list_users":
            return await _http_json("GET", "https://api.notion.com/v1/users", headers=hdrs)
        raise ValidationError(f"Unknown Notion tool '{tool_name}'.")


class RealSlackAdapter(NativeProviderAdapter):
    provider_id = "slack"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="list_channels",
                description="List Slack channels visible to this token.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="read_messages",
                description="Read recent messages from a Slack channel.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "channel": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                    },
                    "required": ["channel"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="post_message",
                description="Post a message to a Slack channel (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {"channel": {"type": "string"}, "text": {"type": "string"}},
                    "required": ["channel", "text"],
                },
                risk_level="sensitive",
                requires_approval=True,
            ),
        ]

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Slack Bot/User OAuth Token")
        try:
            res = await _http_json(
                "POST", "https://slack.com/api/auth.test", headers={"Authorization": f"Bearer {token}"}
            )
            if not res.get("ok"):
                return HealthCheckResult(
                    healthy=False,
                    auth_state="expired",
                    status="expired",
                    message=f"Slack auth failed: {res.get('error', 'unknown_error')}",
                )
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected to Slack team '{res.get('team', '')}' as {res.get('user', account_alias)}.",
            )
        except (AuthExpiredError, DownstreamError) as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = _require_token(connection_id, "Slack")
        hdrs = {"Authorization": f"Bearer {token}"}
        if tool_name == "list_channels":
            return await _http_json("GET", "https://slack.com/api/conversations.list", headers=hdrs, params={"limit": 50})
        if tool_name == "read_messages":
            return await _http_json(
                "GET",
                "https://slack.com/api/conversations.history",
                headers=hdrs,
                params={"channel": str(arguments["channel"]), "limit": int(arguments.get("limit", 20))},
            )
        if tool_name == "post_message":
            return await _http_json(
                "POST",
                "https://slack.com/api/chat.postMessage",
                headers=hdrs,
                json_body={"channel": str(arguments["channel"]), "text": str(arguments["text"])},
            )
        raise ValidationError(f"Unknown Slack tool '{tool_name}'.")


class RealGmailAdapter(NativeProviderAdapter):
    provider_id = "gmail"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="get_profile",
                description="Fetch the authenticated Gmail address and mailbox counts.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="search_emails",
                description="Search Gmail message IDs using standard Gmail query syntax.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "default": ""},
                        "max_results": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10},
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_unread_emails",
                description="List unread Gmail messages (uses query 'is:unread').",
                input_schema={
                    "type": "object",
                    "properties": {
                        "max_results": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10},
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="read_email",
                description="Read metadata headers and snippet for a Gmail message ID.",
                input_schema={
                    "type": "object",
                    "properties": {"message_id": {"type": "string"}},
                    "required": ["message_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_attachments",
                description="List attachment filenames, MIME types, and sizes for a Gmail message ID (metadata only).",
                input_schema={
                    "type": "object",
                    "properties": {"message_id": {"type": "string"}},
                    "required": ["message_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="send_email",
                description="Send an email via Gmail (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "to": {"type": "string"},
                        "subject": {"type": "string"},
                        "body": {"type": "string"},
                    },
                    "required": ["to", "subject", "body"],
                },
                risk_level="sensitive",
                requires_approval=True,
            ),
        ]

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Google OAuth access token (or click Sign in with Google)")
        try:
            prof = await _http_json(
                "GET",
                "https://gmail.googleapis.com/gmail/v1/users/me/profile",
                headers={"Authorization": f"Bearer {token}"},
            )
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected to Gmail as {prof.get('emailAddress', account_identity)}.",
            )
        except AuthExpiredError as exc:
            return HealthCheckResult(healthy=False, auth_state="expired", status="expired", message=exc.message)
        except DownstreamError as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = await _require_google_token(connection_id, "Gmail")
        hdrs = {"Authorization": f"Bearer {token}"}
        if tool_name == "get_profile":
            return await _http_json("GET", "https://gmail.googleapis.com/gmail/v1/users/me/profile", headers=hdrs)
        if tool_name == "search_emails":
            return await _http_json(
                "GET",
                "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                headers=hdrs,
                params={"q": str(arguments.get("query", "")), "maxResults": int(arguments.get("max_results", 10))},
            )
        if tool_name == "list_unread_emails":
            return await _http_json(
                "GET",
                "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                headers=hdrs,
                params={"q": "is:unread", "maxResults": int(arguments.get("max_results", 10))},
            )
        if tool_name == "read_email":
            mid = _path_seg(arguments["message_id"])
            return await _http_json(
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{mid}",
                headers=hdrs,
                params={"format": "metadata"},
            )
        if tool_name == "list_attachments":
            mid = _path_seg(arguments["message_id"])
            msg = await _http_json(
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{mid}",
                headers=hdrs,
                params={"format": "full"},
            )
            attachments: list[dict[str, Any]] = []

            def _walk(part: Any) -> None:
                if not isinstance(part, dict):
                    return
                fname = part.get("filename")
                body = part.get("body", {}) if isinstance(part.get("body"), dict) else {}
                if fname and body.get("attachmentId"):
                    attachments.append(
                        {
                            "filename": fname,
                            "mime_type": part.get("mimeType"),
                            "size": body.get("size"),
                            "attachment_id": body.get("attachmentId"),
                        }
                    )
                for sub in part.get("parts") or []:
                    _walk(sub)

            _walk(msg.get("payload"))
            return {"message_id": str(arguments["message_id"]), "attachments": attachments}
        if tool_name == "send_email":
            email_msg = EmailMessage()
            email_msg["To"] = str(arguments["to"])
            email_msg["Subject"] = str(arguments["subject"])
            email_msg.set_content(str(arguments["body"]))
            raw = base64.urlsafe_b64encode(email_msg.as_bytes()).decode("ascii")
            return await _http_json(
                "POST",
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers=hdrs,
                json_body={"raw": raw},
            )
        raise ValidationError(f"Unknown Gmail tool '{tool_name}'.")


class RealGoogleDriveAdapter(NativeProviderAdapter):
    provider_id = "google_drive"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="search_files",
                description="Search Google Drive files accessible to this account.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "default": ""},
                        "page_size": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="get_file_metadata",
                description="Read metadata for a specific Google Drive file ID.",
                input_schema={
                    "type": "object",
                    "properties": {"file_id": {"type": "string"}},
                    "required": ["file_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="export_google_doc",
                description="Export a Google Doc file from Drive as plain text (read-only).",
                input_schema={
                    "type": "object",
                    "properties": {"file_id": {"type": "string"}},
                    "required": ["file_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
        ]

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Google Drive OAuth token")
        try:
            about = await _http_json(
                "GET",
                "https://www.googleapis.com/drive/v3/about",
                headers={"Authorization": f"Bearer {token}"},
                params={"fields": "user(emailAddress,displayName)"},
            )
            email = about.get("user", {}).get("emailAddress", account_identity) if isinstance(about.get("user"), dict) else account_identity
            return HealthCheckResult(
                healthy=True, auth_state="authorized", status="healthy", message=f"Connected to Google Drive ({email})."
            )
        except AuthExpiredError as exc:
            return HealthCheckResult(healthy=False, auth_state="expired", status="expired", message=exc.message)
        except DownstreamError as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = await _require_google_token(connection_id, "Google Drive")
        hdrs = {"Authorization": f"Bearer {token}"}
        if tool_name == "search_files":
            q = str(arguments.get("query", "")).strip()
            params: dict[str, Any] = {
                "pageSize": int(arguments.get("page_size", 20)),
                "fields": "files(id,name,mimeType,modifiedTime,webViewLink)",
            }
            if q:
                params["q"] = q
            return await _http_json("GET", "https://www.googleapis.com/drive/v3/files", headers=hdrs, params=params)
        if tool_name == "get_file_metadata":
            fid = _path_seg(arguments["file_id"])
            return await _http_json(
                "GET",
                f"https://www.googleapis.com/drive/v3/files/{fid}",
                headers=hdrs,
                params={"fields": "id,name,mimeType,size,modifiedTime,owners,webViewLink"},
            )
        if tool_name == "export_google_doc":
            fid = _path_seg(arguments["file_id"])
            return await _http_json(
                "GET",
                f"https://www.googleapis.com/drive/v3/files/{fid}/export",
                headers=hdrs,
                params={"mimeType": "text/plain"},
            )
        raise ValidationError(f"Unknown Google Drive tool '{tool_name}'.")


class RealGoogleSheetsAdapter(NativeProviderAdapter):
    provider_id = "google_sheets"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="get_spreadsheet_metadata",
                description="Fetch spreadsheet title and sheet tab names.",
                input_schema={
                    "type": "object",
                    "properties": {"spreadsheet_id": {"type": "string"}},
                    "required": ["spreadsheet_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="read_range",
                description="Read cell values from a Google Sheet range.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "spreadsheet_id": {"type": "string"},
                        "range": {"type": "string"},
                    },
                    "required": ["spreadsheet_id", "range"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="append_row",
                description="Append a row to a Google Sheet (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "spreadsheet_id": {"type": "string"},
                        "range": {"type": "string"},
                        "values": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["spreadsheet_id", "range", "values"],
                },
                risk_level="write",
                requires_approval=True,
            ),
            ToolDefinition(
                raw_name="update_range",
                description="Overwrite cell values in a Google Sheet range (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "spreadsheet_id": {"type": "string"},
                        "range": {"type": "string"},
                        "values": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
                    },
                    "required": ["spreadsheet_id", "range", "values"],
                },
                risk_level="write",
                requires_approval=True,
            ),
        ]

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Google Sheets OAuth token")
        return HealthCheckResult(
            healthy=True,
            auth_state="authorized",
            status="healthy",
            message="OAuth token stored in vault (verified on first spreadsheet call).",
        )

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = await _require_google_token(connection_id, "Google Sheets")
        hdrs = {"Authorization": f"Bearer {token}"}
        sid = _path_seg(arguments["spreadsheet_id"])
        if tool_name == "get_spreadsheet_metadata":
            return await _http_json(
                "GET",
                f"https://sheets.googleapis.com/v4/spreadsheets/{sid}",
                headers=hdrs,
                params={"fields": "spreadsheetId,properties.title,sheets.properties(sheetId,title,gridProperties)"},
            )
        rng = _path_seg(arguments["range"])
        if tool_name == "read_range":
            return await _http_json(
                "GET", f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{rng}", headers=hdrs
            )
        if tool_name == "append_row":
            return await _http_json(
                "POST",
                f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{rng}:append",
                headers=hdrs,
                params={"valueInputOption": "USER_ENTERED"},
                json_body={"values": [list(arguments["values"])]},
            )
        if tool_name == "update_range":
            return await _http_json(
                "PUT",
                f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{rng}",
                headers=hdrs,
                params={"valueInputOption": "USER_ENTERED"},
                json_body={"values": list(arguments["values"])},
            )
        raise ValidationError(f"Unknown Google Sheets tool '{tool_name}'.")


class RealGoogleCalendarAdapter(NativeProviderAdapter):
    provider_id = "google_calendar"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="list_events",
                description="List upcoming events from the primary Google Calendar.",
                input_schema={
                    "type": "object",
                    "properties": {"max_results": {"type": "integer", "minimum": 1, "maximum": 50, "default": 15}},
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="create_event",
                description="Create an event on the primary Google Calendar (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string"},
                        "start_iso": {"type": "string", "description": "RFC3339 timestamp"},
                        "end_iso": {"type": "string", "description": "RFC3339 timestamp"},
                        "description": {"type": "string", "default": ""},
                    },
                    "required": ["summary", "start_iso", "end_iso"],
                },
                risk_level="write",
                requires_approval=True,
            ),
        ]

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        token = _extract_token(connection_id)
        if not token:
            return _missing_token_health("Google Calendar OAuth token")
        try:
            await _http_json(
                "GET",
                "https://www.googleapis.com/calendar/v3/users/me/calendarList",
                headers={"Authorization": f"Bearer {token}"},
                params={"maxResults": 1},
            )
            return HealthCheckResult(
                healthy=True, auth_state="authorized", status="healthy", message="Connected to Google Calendar."
            )
        except AuthExpiredError as exc:
            return HealthCheckResult(healthy=False, auth_state="expired", status="expired", message=exc.message)
        except DownstreamError as exc:
            return HealthCheckResult(healthy=False, auth_state="error", status="error", message=exc.message)

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        token = await _require_google_token(connection_id, "Google Calendar")
        hdrs = {"Authorization": f"Bearer {token}"}
        if tool_name == "list_events":
            return await _http_json(
                "GET",
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                headers=hdrs,
                params={"maxResults": int(arguments.get("max_results", 15)), "singleEvents": "true", "orderBy": "startTime"},
            )
        if tool_name == "create_event":
            return await _http_json(
                "POST",
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                headers=hdrs,
                json_body={
                    "summary": str(arguments["summary"]),
                    "description": str(arguments.get("description", "")),
                    "start": {"dateTime": str(arguments["start_iso"])},
                    "end": {"dateTime": str(arguments["end_iso"])},
                },
            )
        raise ValidationError(f"Unknown Google Calendar tool '{tool_name}'.")
