"""Mock GitHub native adapter (Phase 1 synthetic repositories)."""

from __future__ import annotations

from typing import Any

from app.core.errors import NotFoundError
from app.providers.base import HealthCheckResult, NativeProviderAdapter, ToolDefinition

_SYNTHETIC_REPOS: dict[str, list[dict[str, Any]]] = {
    "personal": [
        {
            "name": "relayvault",
            "visibility": "private",
            "language": "Python",
            "description": "Universal multi-account MCP gateway (Phase 1 portfolio project).",
            "updated_at": "2026-12-22",
        },
        {
            "name": "dbms-lab-submissions",
            "visibility": "public",
            "language": "SQL",
            "description": "B.Tech DBMS coursework schemas and practice queries.",
            "updated_at": "2026-12-10",
        },
        {
            "name": "expense-analyzer-cli",
            "visibility": "public",
            "language": "Python",
            "description": "CSV monthly expense summarizer.",
            "updated_at": "2026-11-28",
        },
    ]
}

_GITHUB_TOOLS: list[ToolDefinition] = [
    ToolDefinition(
        raw_name="list_repositories",
        description="[MOCK] List synthetic GitHub repositories for this account.",
        input_schema={
            "type": "object",
            "properties": {
                "visibility": {
                    "type": "string",
                    "enum": ["all", "public", "private"],
                    "default": "all",
                }
            },
            "additionalProperties": False,
        },
        risk_level="read",
        requires_approval=False,
        metadata={"is_mock": True, "scope": "repo:read"},
    ),
]


class MockGitHubAdapter(NativeProviderAdapter):
    provider_id = "github_mock"

    def discover_tools(self) -> list[ToolDefinition]:
        return list(_GITHUB_TOOLS)

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        if not has_credential or auth_state in {"expired", "revoked"}:
            return HealthCheckResult(
                healthy=False,
                auth_state=auth_state if has_credential else "revoked",
                status="expired",
                message="Mock GitHub token expired or missing. Reconnect to restore.",
            )
        return HealthCheckResult(
            healthy=True,
            auth_state="authorized",
            status="healthy",
            message=f"Mock GitHub healthy ({account_identity or account_alias}). Synthetic data only.",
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
        if tool_name != "list_repositories":
            raise NotFoundError(f"Unknown GitHub mock tool '{tool_name}'.")
        vis = str(arguments.get("visibility", "all"))
        repos = _SYNTHETIC_REPOS.get(account_alias, [])
        if vis != "all":
            repos = [r for r in repos if r["visibility"] == vis]
        return {
            "account": account_identity or f"@{account_alias}-demo",
            "count": len(repos),
            "repositories": repos,
            "note": "SYNTHETIC DEMO DATA — no real GitHub API called.",
        }
