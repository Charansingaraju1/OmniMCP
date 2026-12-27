"""Extended official API adapters for OmniMCP: Google Docs, Google Tasks, Vercel, Cloudflare, YouTube.

Security invariants:
- TLS verification is always enabled (verify=True).
- Credentials are read strictly in memory from CredentialVault and never returned or logged.
- Vercel env var tool strips secret values completely (returns names/targets/types only).
- Every mutating/external-impact tool sets requires_approval=True.
- Dynamic URL path segments are percent-encoded with quote(..., safe='') to stop path injection.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from app.core.errors import AuthExpiredError, DownstreamError, ValidationError
from app.providers.base import HealthCheckResult, NativeProviderAdapter, ToolDefinition
from app.providers.real_adapters import (
    _extract_token,
    _http_json,
    _missing_token_health,
    _require_google_token,
    _require_token,
)


def _q(segment: Any) -> str:
    return quote(str(segment).strip(), safe="")


class RealGoogleDocsAdapter(NativeProviderAdapter):
    provider_id = "google_docs"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="get_document",
                description="Read title and plain text content of an authorized Google Doc.",
                input_schema={
                    "type": "object",
                    "properties": {"document_id": {"type": "string"}},
                    "required": ["document_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="append_text",
                description="Append text to the end of a Google Doc (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "document_id": {"type": "string"},
                        "text": {"type": "string"},
                    },
                    "required": ["document_id", "text"],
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
            return _missing_token_health("Google Docs OAuth token")
        return HealthCheckResult(
            healthy=True,
            auth_state="authorized",
            status="healthy",
            message="OAuth token stored in vault (verified on first Docs API call).",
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
        token = await _require_google_token(connection_id, "Google Docs")
        hdrs = {"Authorization": f"Bearer {token}"}
        doc_id = _q(arguments["document_id"])
        if tool_name == "get_document":
            data = await _http_json(
                "GET", f"https://docs.googleapis.com/v1/documents/{doc_id}", headers=hdrs
            )
            parts: list[str] = []
            for elem in data.get("body", {}).get("content", []) if isinstance(data.get("body"), dict) else []:
                para = elem.get("paragraph") if isinstance(elem, dict) else None
                if isinstance(para, dict):
                    for run in para.get("elements", []):
                        tr = run.get("textRun") if isinstance(run, dict) else None
                        if isinstance(tr, dict) and isinstance(tr.get("content"), str):
                            parts.append(tr["content"])
            return {
                "document_id": data.get("documentId", arguments["document_id"]),
                "title": data.get("title", ""),
                "text": "".join(parts)[:16000],
            }
        if tool_name == "append_text":
            text = str(arguments["text"])
            return await _http_json(
                "POST",
                f"https://docs.googleapis.com/v1/documents/{doc_id}:batchUpdate",
                headers=hdrs,
                json_body={
                    "requests": [
                        {
                            "insertText": {
                                "endOfSegmentLocation": {},
                                "text": text,
                            }
                        }
                    ]
                },
            )
        raise ValidationError(f"Unknown Google Docs tool '{tool_name}'.")


class RealGoogleTasksAdapter(NativeProviderAdapter):
    provider_id = "google_tasks"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="list_task_lists",
                description="List Google Tasks lists accessible to this account.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_tasks",
                description="List tasks inside a Google Tasks list (default '@default').",
                input_schema={
                    "type": "object",
                    "properties": {
                        "tasklist_id": {"type": "string", "default": "@default"},
                        "show_completed": {"type": "boolean", "default": False},
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="create_task",
                description="Create a task in Google Tasks (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "tasklist_id": {"type": "string", "default": "@default"},
                        "title": {"type": "string"},
                        "notes": {"type": "string", "default": ""},
                        "due": {"type": "string", "default": ""},
                    },
                    "required": ["title"],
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
            return _missing_token_health("Google Tasks OAuth token")
        try:
            fresh = await _require_google_token(connection_id, "Google Tasks")
            await _http_json(
                "GET",
                "https://tasks.googleapis.com/tasks/v1/users/@me/lists",
                headers={"Authorization": f"Bearer {fresh}"},
                params={"maxResults": 1},
            )
            return HealthCheckResult(
                healthy=True, auth_state="authorized", status="healthy", message="Connected to Google Tasks."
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
        token = await _require_google_token(connection_id, "Google Tasks")
        hdrs = {"Authorization": f"Bearer {token}"}
        if tool_name == "list_task_lists":
            return await _http_json("GET", "https://tasks.googleapis.com/tasks/v1/users/@me/lists", headers=hdrs)
        list_id = _q(arguments.get("tasklist_id", "@default"))
        if tool_name == "list_tasks":
            return await _http_json(
                "GET",
                f"https://tasks.googleapis.com/tasks/v1/lists/{list_id}/tasks",
                headers=hdrs,
                params={"showCompleted": str(bool(arguments.get("show_completed", False))).lower()},
            )
        if tool_name == "create_task":
            body: dict[str, Any] = {"title": str(arguments["title"])}
            if arguments.get("notes"):
                body["notes"] = str(arguments["notes"])
            if arguments.get("due"):
                body["due"] = str(arguments["due"])
            return await _http_json(
                "POST", f"https://tasks.googleapis.com/tasks/v1/lists/{list_id}/tasks", headers=hdrs, json_body=body
            )
        raise ValidationError(f"Unknown Google Tasks tool '{tool_name}'.")


class RealVercelAdapter(NativeProviderAdapter):
    provider_id = "vercel"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="list_teams",
                description="List Vercel teams accessible to this token.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_projects",
                description="List Vercel projects (optionally scoped to a team_id).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "team_id": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_deployments",
                description="List deployment history and statuses for a Vercel account/project.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "string"},
                        "team_id": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                    },
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="get_deployment_events",
                description="Inspect build events and errors for a Vercel deployment.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "deployment_id": {"type": "string"},
                        "team_id": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 100},
                    },
                    "required": ["deployment_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_domains",
                description="List domains linked to this Vercel account or team.",
                input_schema={"type": "object", "properties": {"team_id": {"type": "string"}}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="get_domain_config",
                description="Inspect DNS/verification configuration for a Vercel domain.",
                input_schema={
                    "type": "object",
                    "properties": {"domain": {"type": "string"}, "team_id": {"type": "string"}},
                    "required": ["domain"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_project_env_names",
                description="List environment variable NAMES and targets only — secret values are never exposed.",
                input_schema={
                    "type": "object",
                    "properties": {"project_id": {"type": "string"}, "team_id": {"type": "string"}},
                    "required": ["project_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="redeploy_production",
                description="Trigger a Vercel production redeployment (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "deployment_id": {"type": "string"},
                        "project_name": {"type": "string"},
                        "team_id": {"type": "string"},
                    },
                    "required": ["deployment_id", "project_name"],
                },
                risk_level="sensitive",
                requires_approval=True,
            ),
            ToolDefinition(
                raw_name="delete_deployment",
                description="Delete a Vercel deployment permanently (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {"deployment_id": {"type": "string"}, "team_id": {"type": "string"}},
                    "required": ["deployment_id"],
                },
                risk_level="destructive",
                requires_approval=True,
            ),
        ]

    def _headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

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
            return _missing_token_health("Vercel Access Token")
        try:
            me = await _http_json("GET", "https://api.vercel.com/v2/user", headers=self._headers(token))
            user = me.get("user", {}) if isinstance(me.get("user"), dict) else {}
            ident = str(user.get("email") or user.get("username") or account_alias)
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected to Vercel as {ident}.",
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
        token = _require_token(connection_id, "Vercel")
        hdrs = self._headers(token)
        team_params: dict[str, Any] = {}
        if arguments.get("team_id"):
            team_params["teamId"] = str(arguments["team_id"])

        if tool_name == "list_teams":
            return await _http_json("GET", "https://api.vercel.com/v2/teams", headers=hdrs)
        if tool_name == "list_projects":
            params = {**team_params, "limit": int(arguments.get("limit", 20))}
            data = await _http_json("GET", "https://api.vercel.com/v10/projects", headers=hdrs, params=params)
            projects = data.get("projects", []) if isinstance(data.get("projects"), list) else []
            return {
                "projects": [
                    {
                        "id": p.get("id"),
                        "name": p.get("name"),
                        "framework": p.get("framework"),
                        "link": p.get("link"),
                        "updatedAt": p.get("updatedAt"),
                    }
                    for p in projects
                    if isinstance(p, dict)
                ]
            }
        if tool_name == "list_deployments":
            params = {**team_params, "limit": int(arguments.get("limit", 20))}
            if arguments.get("project_id"):
                params["projectId"] = str(arguments["project_id"])
            return await _http_json("GET", "https://api.vercel.com/v6/deployments", headers=hdrs, params=params)
        if tool_name == "get_deployment_events":
            did = _q(arguments["deployment_id"])
            params = {**team_params, "limit": int(arguments.get("limit", 100))}
            return await _http_json("GET", f"https://api.vercel.com/v3/deployments/{did}/events", headers=hdrs, params=params)
        if tool_name == "list_domains":
            return await _http_json("GET", "https://api.vercel.com/v5/domains", headers=hdrs, params=team_params)
        if tool_name == "get_domain_config":
            dom = _q(arguments["domain"])
            return await _http_json("GET", f"https://api.vercel.com/v6/domains/{dom}/config", headers=hdrs, params=team_params)
        if tool_name == "list_project_env_names":
            pid = _q(arguments["project_id"])
            data = await _http_json("GET", f"https://api.vercel.com/v9/projects/{pid}/env", headers=hdrs, params=team_params)
            envs = data.get("envs", []) if isinstance(data.get("envs"), list) else []
            # SECURITY: strip `value` so secrets are never returned to callers or AI models.
            return {
                "env_vars": [
                    {
                        "key": e.get("key"),
                        "target": e.get("target"),
                        "type": e.get("type"),
                        "id": e.get("id"),
                    }
                    for e in envs
                    if isinstance(e, dict)
                ],
                "note": "Values are intentionally withheld for security.",
            }
        if tool_name == "redeploy_production":
            return await _http_json(
                "POST",
                "https://api.vercel.com/v13/deployments",
                headers=hdrs,
                params=team_params,
                json_body={
                    "deploymentId": str(arguments["deployment_id"]),
                    "name": str(arguments["project_name"]),
                    "target": "production",
                },
            )
        if tool_name == "delete_deployment":
            did = _q(arguments["deployment_id"])
            return await _http_json("DELETE", f"https://api.vercel.com/v13/deployments/{did}", headers=hdrs, params=team_params)
        raise ValidationError(f"Unknown Vercel tool '{tool_name}'.")


class RealCloudflareAdapter(NativeProviderAdapter):
    provider_id = "cloudflare"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="list_accounts",
                description="List Cloudflare accounts accessible to this API token.",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_zones",
                description="List Cloudflare domains/zones accessible to this token.",
                input_schema={
                    "type": "object",
                    "properties": {"account_id": {"type": "string"}, "per_page": {"type": "integer", "default": 25}},
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_dns_records",
                description="Inspect DNS records for a Cloudflare zone_id.",
                input_schema={
                    "type": "object",
                    "properties": {"zone_id": {"type": "string"}, "per_page": {"type": "integer", "default": 50}},
                    "required": ["zone_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_workers",
                description="List Cloudflare Workers scripts for an account_id.",
                input_schema={
                    "type": "object",
                    "properties": {"account_id": {"type": "string"}},
                    "required": ["account_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_pages_projects",
                description="List Cloudflare Pages projects for an account_id.",
                input_schema={
                    "type": "object",
                    "properties": {"account_id": {"type": "string"}},
                    "required": ["account_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_pages_deployments",
                description="List recent deployments for a Cloudflare Pages project.",
                input_schema={
                    "type": "object",
                    "properties": {"account_id": {"type": "string"}, "project_name": {"type": "string"}},
                    "required": ["account_id", "project_name"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="create_dns_record",
                description="Create a Cloudflare DNS record (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "zone_id": {"type": "string"},
                        "type": {"type": "string"},
                        "name": {"type": "string"},
                        "content": {"type": "string"},
                        "proxied": {"type": "boolean", "default": False},
                    },
                    "required": ["zone_id", "type", "name", "content"],
                },
                risk_level="sensitive",
                requires_approval=True,
            ),
            ToolDefinition(
                raw_name="delete_dns_record",
                description="Delete a Cloudflare DNS record (requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {"zone_id": {"type": "string"}, "record_id": {"type": "string"}},
                    "required": ["zone_id", "record_id"],
                },
                risk_level="destructive",
                requires_approval=True,
            ),
        ]

    def _headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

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
            return _missing_token_health("Cloudflare API Token")
        try:
            res = await _http_json(
                "GET", "https://api.cloudflare.com/client/v4/user/tokens/verify", headers=self._headers(token)
            )
            ok = bool(res.get("success"))
            status_val = res.get("result", {}).get("status", "") if isinstance(res.get("result"), dict) else ""
            return HealthCheckResult(
                healthy=ok and status_val == "active",
                auth_state="authorized" if ok and status_val == "active" else "expired",
                status="healthy" if ok and status_val == "active" else "expired",
                message=f"Cloudflare token status: {status_val or ('ok' if ok else 'invalid')}.",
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
        token = _require_token(connection_id, "Cloudflare")
        hdrs = self._headers(token)
        base = "https://api.cloudflare.com/client/v4"
        if tool_name == "list_accounts":
            return await _http_json("GET", f"{base}/accounts", headers=hdrs)
        if tool_name == "list_zones":
            params: dict[str, Any] = {"per_page": int(arguments.get("per_page", 25))}
            if arguments.get("account_id"):
                params["account.id"] = str(arguments["account_id"])
            return await _http_json("GET", f"{base}/zones", headers=hdrs, params=params)
        if tool_name == "list_dns_records":
            zid = _q(arguments["zone_id"])
            return await _http_json(
                "GET", f"{base}/zones/{zid}/dns_records", headers=hdrs, params={"per_page": int(arguments.get("per_page", 50))}
            )
        if tool_name == "list_workers":
            aid = _q(arguments["account_id"])
            return await _http_json("GET", f"{base}/accounts/{aid}/workers/scripts", headers=hdrs)
        if tool_name == "list_pages_projects":
            aid = _q(arguments["account_id"])
            return await _http_json("GET", f"{base}/accounts/{aid}/pages/projects", headers=hdrs)
        if tool_name == "list_pages_deployments":
            aid, proj = _q(arguments["account_id"]), _q(arguments["project_name"])
            return await _http_json("GET", f"{base}/accounts/{aid}/pages/projects/{proj}/deployments", headers=hdrs)
        if tool_name == "create_dns_record":
            zid = _q(arguments["zone_id"])
            return await _http_json(
                "POST",
                f"{base}/zones/{zid}/dns_records",
                headers=hdrs,
                json_body={
                    "type": str(arguments["type"]),
                    "name": str(arguments["name"]),
                    "content": str(arguments["content"]),
                    "proxied": bool(arguments.get("proxied", False)),
                },
            )
        if tool_name == "delete_dns_record":
            zid, rid = _q(arguments["zone_id"]), _q(arguments["record_id"])
            return await _http_json("DELETE", f"{base}/zones/{zid}/dns_records/{rid}", headers=hdrs)
        raise ValidationError(f"Unknown Cloudflare tool '{tool_name}'.")


class RealYouTubeAdapter(NativeProviderAdapter):
    provider_id = "youtube"

    def discover_tools(self) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                raw_name="get_channel_info",
                description="Fetch authenticated YouTube channel statistics and metadata (1 quota unit).",
                input_schema={"type": "object", "properties": {}},
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_videos",
                description="List recent uploaded videos from the channel uploads playlist.",
                input_schema={
                    "type": "object",
                    "properties": {"max_results": {"type": "integer", "minimum": 1, "maximum": 50, "default": 15}},
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="get_video_metadata",
                description="Inspect snippet, status, and statistics for a video ID.",
                input_schema={
                    "type": "object",
                    "properties": {"video_id": {"type": "string"}},
                    "required": ["video_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_playlists",
                description="List playlists owned by the authenticated YouTube channel.",
                input_schema={
                    "type": "object",
                    "properties": {"max_results": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}},
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="list_comments",
                description="Read top-level comments on a YouTube video.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "video_id": {"type": "string"},
                        "max_results": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                    },
                    "required": ["video_id"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="get_analytics_report",
                description="Fetch views, watch time, and subscriber changes from YouTube Analytics API.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                        "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                    },
                    "required": ["start_date", "end_date"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="prepare_video_metadata",
                description="Validate and return a local draft title/description/tags payload (no API write, 0 quota).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string", "default": ""},
                        "tags": {"type": "array", "items": {"type": "string"}, "default": []},
                    },
                    "required": ["title"],
                },
                risk_level="read",
                requires_approval=False,
            ),
            ToolDefinition(
                raw_name="update_video_metadata",
                description="Update title/description/tags/privacy on a video (50 quota units; requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "video_id": {"type": "string"},
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "tags": {"type": "array", "items": {"type": "string"}},
                        "privacy_status": {"type": "string", "enum": ["private", "unlisted", "public"]},
                    },
                    "required": ["video_id", "title"],
                },
                risk_level="sensitive",
                requires_approval=True,
            ),
            ToolDefinition(
                raw_name="post_comment",
                description="Post a top-level comment on a video (50 quota units; requires human approval).",
                input_schema={
                    "type": "object",
                    "properties": {"video_id": {"type": "string"}, "text": {"type": "string"}},
                    "required": ["video_id", "text"],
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
            return _missing_token_health("YouTube OAuth token (youtube.readonly + yt-analytics.readonly)")
        try:
            fresh = await _require_google_token(connection_id, "YouTube")
            data = await _http_json(
                "GET",
                "https://www.googleapis.com/youtube/v3/channels",
                headers={"Authorization": f"Bearer {fresh}"},
                params={"part": "snippet", "mine": "true"},
            )
            items = data.get("items", []) if isinstance(data.get("items"), list) else []
            title = items[0].get("snippet", {}).get("title", account_alias) if items and isinstance(items[0], dict) else account_alias
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected to YouTube channel '{title}'.",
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
        if tool_name == "prepare_video_metadata":
            title = str(arguments["title"]).strip()
            desc = str(arguments.get("description", ""))
            tags = [str(t).strip() for t in (arguments.get("tags") or []) if str(t).strip()]
            warnings: list[str] = []
            if len(title) > 100:
                warnings.append("YouTube titles are capped at 100 characters.")
            if len(desc) > 5000:
                warnings.append("YouTube descriptions are capped at 5,000 characters.")
            return {
                "draft_only": True,
                "title": title[:100],
                "title_length": len(title),
                "description": desc,
                "description_length": len(desc),
                "tags": tags,
                "warnings": warnings,
                "note": "Draft prepared locally (0 quota used). Publishing requires update_video_metadata with human approval.",
            }

        token = await _require_google_token(connection_id, "YouTube")
        hdrs = {"Authorization": f"Bearer {token}"}
        yt = "https://www.googleapis.com/youtube/v3"

        if tool_name == "get_channel_info":
            return await _http_json(
                "GET", f"{yt}/channels", headers=hdrs, params={"part": "snippet,contentDetails,statistics", "mine": "true"}
            )
        if tool_name == "list_videos":
            ch = await _http_json(
                "GET", f"{yt}/channels", headers=hdrs, params={"part": "contentDetails", "mine": "true"}
            )
            items = ch.get("items", []) if isinstance(ch.get("items"), list) else []
            uploads_id = (
                items[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
                if items and isinstance(items[0], dict)
                else None
            )
            if not uploads_id:
                return {"items": [], "note": "No uploads playlist found on this channel."}
            return await _http_json(
                "GET",
                f"{yt}/playlistItems",
                headers=hdrs,
                params={
                    "part": "snippet,contentDetails",
                    "playlistId": uploads_id,
                    "maxResults": int(arguments.get("max_results", 15)),
                },
            )
        if tool_name == "get_video_metadata":
            return await _http_json(
                "GET",
                f"{yt}/videos",
                headers=hdrs,
                params={"part": "snippet,status,statistics", "id": str(arguments["video_id"])},
            )
        if tool_name == "list_playlists":
            return await _http_json(
                "GET",
                f"{yt}/playlists",
                headers=hdrs,
                params={"part": "snippet,contentDetails", "mine": "true", "maxResults": int(arguments.get("max_results", 20))},
            )
        if tool_name == "list_comments":
            return await _http_json(
                "GET",
                f"{yt}/commentThreads",
                headers=hdrs,
                params={
                    "part": "snippet",
                    "videoId": str(arguments["video_id"]),
                    "maxResults": int(arguments.get("max_results", 20)),
                },
            )
        if tool_name == "get_analytics_report":
            return await _http_json(
                "GET",
                "https://youtubeanalytics.googleapis.com/v2/reports",
                headers=hdrs,
                params={
                    "ids": "channel==MINE",
                    "startDate": str(arguments["start_date"]),
                    "endDate": str(arguments["end_date"]),
                    "metrics": "views,estimatedMinutesWatched,subscribersGained,subscribersLost",
                },
            )
        if tool_name == "update_video_metadata":
            snippet: dict[str, Any] = {"title": str(arguments["title"]), "categoryId": "22"}
            if "description" in arguments:
                snippet["description"] = str(arguments["description"])
            if "tags" in arguments:
                snippet["tags"] = list(arguments["tags"])
            body: dict[str, Any] = {"id": str(arguments["video_id"]), "snippet": snippet}
            parts = ["snippet"]
            if arguments.get("privacy_status"):
                body["status"] = {"privacyStatus": str(arguments["privacy_status"])}
                parts.append("status")
            return await _http_json(
                "PUT", f"{yt}/videos", headers=hdrs, params={"part": ",".join(parts)}, json_body=body
            )
        if tool_name == "post_comment":
            return await _http_json(
                "POST",
                f"{yt}/commentThreads",
                headers=hdrs,
                params={"part": "snippet"},
                json_body={
                    "snippet": {
                        "videoId": str(arguments["video_id"]),
                        "topLevelComment": {"snippet": {"textOriginal": str(arguments["text"])}},
                    }
                },
            )
        raise ValidationError(f"Unknown YouTube tool '{tool_name}'.")
