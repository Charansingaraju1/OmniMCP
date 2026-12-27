"""Explicit, validated, permission-enforced Tool Router."""

from __future__ import annotations

import time
from typing import Any

import jsonschema
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import (
    AmbiguousAccountError,
    ApprovalRequiredError,
    AuthExpiredError,
    ConnectionDisabledError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
    RelayVaultError,
    ValidationError,
)
from app.core.rate_limit import ConnectionRateLimiter
from app.core.redaction import wrap_untrusted_data
from app.db.models import Connection, ToolCatalogEntry, Workspace, utcnow
from app.services.activity_logger import ActivityLogger
from app.services.mcp_client_manager import MCPClientManager, build_mcp_auth_headers
from app.services.permission_engine import PermissionEngine
from app.services.provider_registry import ProviderRegistry
from app.services.usage_tracker import UsageTracker

_global_rate_limiter = ConnectionRateLimiter(default_per_minute=get_settings().rate_limit_per_minute)


class ToolRouter:
    """Routes tool invocations deterministically (no LLM needed for routing)."""

    def __init__(
        self,
        provider_registry: ProviderRegistry | None = None,
        mcp_client: MCPClientManager | None = None,
        permission_engine: PermissionEngine | None = None,
        activity_logger: ActivityLogger | None = None,
        usage_tracker: UsageTracker | None = None,
        rate_limiter: ConnectionRateLimiter | None = None,
    ) -> None:
        self.providers = provider_registry or ProviderRegistry()
        self.mcp_client = mcp_client or MCPClientManager()
        self.permissions = permission_engine or PermissionEngine()
        self.logger = activity_logger or ActivityLogger()
        self.usage = usage_tracker or UsageTracker()
        self.rate_limiter = rate_limiter or _global_rate_limiter

    def resolve_target(
        self,
        db: Session,
        *,
        tool_name: str,
        connection_id: str | None = None,
        provider_id: str | None = None,
        account_alias: str | None = None,
    ) -> tuple[Connection, ToolCatalogEntry]:
        """Resolve exact (connection, tool) or refuse ambiguously."""
        if connection_id:
            conn = db.get(Connection, connection_id)
            if conn is None:
                raise NotFoundError(f"Connection '{connection_id}' not found.")
            tool = db.scalar(
                select(ToolCatalogEntry).where(
                    ToolCatalogEntry.connection_id == conn.id,
                    (ToolCatalogEntry.raw_tool_name == tool_name)
                    | (ToolCatalogEntry.namespaced_name == tool_name),
                )
            )
            if tool is None:
                raise NotFoundError(
                    f"Tool '{tool_name}' is not registered on connection '{conn.display_name}' ({conn.id})."
                )
            return conn, tool

        # Try exact namespaced match (globally unique)
        by_ns = db.scalar(
            select(ToolCatalogEntry).where(ToolCatalogEntry.namespaced_name == tool_name)
        )
        if by_ns is not None:
            conn = db.get(Connection, by_ns.connection_id)
            if conn is None:
                raise NotFoundError(f"Connection for tool '{tool_name}' no longer exists.")
            return conn, by_ns

        # Otherwise require unambiguous match via provider_id / account_alias
        stmt = (
            select(Connection, ToolCatalogEntry)
            .join(ToolCatalogEntry, ToolCatalogEntry.connection_id == Connection.id)
            .where(ToolCatalogEntry.raw_tool_name == tool_name)
        )
        if provider_id:
            stmt = stmt.where(Connection.provider_id == provider_id)
        if account_alias:
            stmt = stmt.where(Connection.account_alias == account_alias.strip().lower())
        matches = list(db.execute(stmt).all())

        if not matches:
            raise NotFoundError(
                f"No connection provides tool '{tool_name}'. Call list_connections or search_available_tools first."
            )
        if len(matches) > 1:
            # Allow explicit user-designated Primary account to resolve provider default
            # across shared activities (College, YouTube, Stickman, etc.) — never guess otherwise.
            primaries = [
                (c, t)
                for c, t in matches
                if c.enabled and bool((c.config_json or {}).get("is_primary"))
            ]
            if len(primaries) == 1:
                return primaries[0][0], primaries[0][1]
            candidates = [
                {
                    "connection_id": c.id,
                    "display_name": c.display_name,
                    "account_alias": c.account_alias,
                    "provider_id": c.provider_id,
                    "namespaced_name": t.namespaced_name,
                    "is_primary": bool((c.config_json or {}).get("is_primary")),
                }
                for c, t in matches
            ]
            raise AmbiguousAccountError(
                f"Tool '{tool_name}' exists on {len(matches)} accounts. "
                "Specify an explicit connection_id (or mark one account as Primary). Never guessing silently.",
                details={"candidates": candidates},
            )
        return matches[0][0], matches[0][1]

    async def invoke(
        self,
        db: Session,
        *,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        connection_id: str | None = None,
        provider_id: str | None = None,
        account_alias: str | None = None,
        approval_id: str | None = None,
        actor: str = "mcp_client",
    ) -> dict[str, Any]:
        args = arguments if arguments is not None else {}
        start = time.perf_counter()

        conn, tool = self.resolve_target(
            db,
            tool_name=tool_name,
            connection_id=connection_id,
            provider_id=provider_id,
            account_alias=account_alias,
        )
        ws = db.get(Workspace, conn.workspace_id)
        if ws is None:
            raise NotFoundError(f"Workspace '{conn.workspace_id}' not found.")

        def _record(status: str, summary: str) -> None:
            duration = (time.perf_counter() - start) * 1000.0
            self.usage.record(
                db,
                connection_id=conn.id,
                provider_id=conn.provider_id,
                workspace_id=conn.workspace_id,
                tool_name=tool.raw_tool_name,
                duration_ms=duration,
                status="ok" if status == "success" else status,
                commit=False,
            )
            self.logger.log(
                db,
                action="tool.invoke",
                status=status,
                actor=actor,
                connection_id=conn.id,
                connection_label=conn.display_name,
                workspace_id=conn.workspace_id,
                tool_name=tool.raw_tool_name,
                summary=summary,
                metadata={"namespaced_name": tool.namespaced_name, "risk_level": tool.risk_level},
                commit=True,
            )

        try:
            if not conn.enabled:
                raise ConnectionDisabledError(
                    f"Connection '{conn.display_name}' ({conn.id}) is disabled."
                )
            if not tool.enabled:
                raise PermissionDeniedError(
                    f"Tool '{tool.raw_tool_name}' is disabled on '{conn.display_name}'."
                )
            if conn.auth_state in {"expired", "revoked"}:
                raise AuthExpiredError(
                    f"Authorization for '{conn.display_name}' ({conn.account_alias}) is {conn.auth_state}. "
                    "Reconnect it in the RelayVault dashboard.",
                    details={"connection_id": conn.id, "auth_state": conn.auth_state},
                )

            # Validate input JSON schema strictly
            try:
                jsonschema.validate(instance=args, schema=tool.input_schema)
            except jsonschema.ValidationError as exc:
                raise ValidationError(
                    f"Invalid arguments for '{tool.namespaced_name}': {exc.message}",
                    details={"path": list(exc.absolute_path)},
                ) from exc

            # Rate limit per connection
            self.rate_limiter.check(conn.id, get_settings().rate_limit_per_minute)

            # Enforce workspace policy + read-only default + bound human approvals
            consumed = self.permissions.enforce(
                db,
                connection=conn,
                workspace=ws,
                tool=tool,
                arguments=args,
                approval_id=approval_id,
                actor=actor,
            )

            # Dispatch to adapter or downstream MCP server
            if conn.integration_type == "native":
                adapter = self.providers.get_adapter(conn.provider_id)
                if adapter is None:
                    raise NotFoundError(f"Adapter '{conn.provider_id}' not loaded.")
                raw_result = await adapter.execute_tool(
                    connection_id=conn.id,
                    account_alias=conn.account_alias,
                    account_identity=conn.account_identity,
                    tool_name=tool.raw_tool_name,
                    arguments=args,
                )
            else:
                raw_result = await self.mcp_client.call_tool(
                    transport_type=conn.transport_type,
                    config_json=dict(conn.config_json or {}),
                    user_approved_command=conn.user_approved_command,
                    tool_name=tool.raw_tool_name,
                    arguments=args,
                    headers=build_mcp_auth_headers(conn.credential_ref),
                )

            conn.last_successful_at = utcnow()
            conn.status = "healthy"
            db.commit()

            envelope = wrap_untrusted_data(
                connection_id=conn.id,
                provider=conn.provider_id,
                account_alias=conn.account_alias,
                workspace=ws.name,
                tool_name=tool.raw_tool_name,
                is_mock=conn.is_mock,
                payload=raw_result,
            )
            if consumed is not None:
                envelope["approval_consumed"] = consumed.id
            _record(
                "success",
                f"Executed '{tool.raw_tool_name}' on '{conn.display_name}'"
                + (f" (approval {consumed.id} consumed)." if consumed else "."),
            )
            return envelope

        except (ApprovalRequiredError, PermissionDeniedError, RateLimitedError, ConnectionDisabledError, AuthExpiredError) as exc:
            _record("blocked", exc.message)
            raise
        except RelayVaultError as exc:
            _record("error", exc.message)
            raise
        except Exception as exc:
            _record("error", f"Unexpected tool failure: {type(exc).__name__}")
            raise
