"""Multi-account connection registry with strict isolation and vault integration."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, SecurityPolicyError, ValidationError
from app.core.security import validate_local_stdio_command, validate_remote_mcp_url
from app.db.models import Connection, ProviderRecord, ToolCatalogEntry, Workspace, utcnow
from app.schemas.api import (
    ConnectionCreate,
    ConnectionOut,
    ConnectionUpdate,
    CustomMcpImportRequest,
)
from app.services.activity_logger import ActivityLogger
from app.services.credential_vault import build_credential_ref, get_vault
from app.services.mcp_client_manager import MCPClientManager, build_mcp_auth_headers
from app.services.oauth_manager import OAuthManager
from app.services.provider_registry import ProviderRegistry
from app.services.tool_discovery import ToolDiscoveryService


class ConnectionRegistry:
    """Manages independent connections across providers and workspaces."""

    def __init__(
        self,
        provider_registry: ProviderRegistry | None = None,
        tool_discovery: ToolDiscoveryService | None = None,
        mcp_client: MCPClientManager | None = None,
        oauth_manager: OAuthManager | None = None,
        activity_logger: ActivityLogger | None = None,
    ) -> None:
        self.providers = provider_registry or ProviderRegistry()
        self.discovery = tool_discovery or ToolDiscoveryService()
        self.mcp_client = mcp_client or MCPClientManager()
        self.oauth = oauth_manager or OAuthManager()
        self.logger = activity_logger or ActivityLogger()

    def _to_out(self, db: Session, conn: Connection, tool_count: int | None = None) -> ConnectionOut:
        vault = get_vault()
        prov = db.get(ProviderRecord, conn.provider_id)
        ws = db.get(Workspace, conn.workspace_id)
        if tool_count is None:
            tool_count = int(
                db.scalar(
                    select(func.count(ToolCatalogEntry.id)).where(
                        ToolCatalogEntry.connection_id == conn.id
                    )
                )
                or 0
            )
        return ConnectionOut(
            id=conn.id,
            provider_id=conn.provider_id,
            provider_name=prov.name if prov else conn.provider_id,
            workspace_id=conn.workspace_id,
            workspace_name=ws.name if ws else conn.workspace_id,
            display_name=conn.display_name,
            account_alias=conn.account_alias,
            account_identity=conn.account_identity,
            integration_type=conn.integration_type,
            transport_type=conn.transport_type,
            credential_ref=conn.credential_ref,
            has_credential=vault.exists(conn.credential_ref),
            auth_method=conn.auth_method,
            auth_state=conn.auth_state,
            status=conn.status,
            enabled=conn.enabled,
            is_mock=conn.is_mock,
            permission_mode=conn.permission_mode,
            granted_permissions=list(conn.granted_permissions or []),
            config_json=dict(conn.config_json or {}),
            user_approved_command=conn.user_approved_command,
            last_health_message=conn.last_health_message,
            tool_count=tool_count,
            created_at=conn.created_at,
            updated_at=conn.updated_at,
            last_successful_at=conn.last_successful_at,
        )

    def _clear_sibling_primary(
        self,
        db: Session,
        provider_id: str,
        *,
        owner_user_id: str | None = None,
        exclude_id: str | None = None,
    ) -> None:
        """Ensure at most one account is flagged Primary per provider for an owner."""
        stmt = select(Connection).where(Connection.provider_id == provider_id)
        if owner_user_id is not None:
            stmt = stmt.where(Connection.owner_user_id == owner_user_id)
        else:
            stmt = stmt.where(Connection.owner_user_id.is_(None))
        for sib in db.scalars(stmt).all():
            if exclude_id and sib.id == exclude_id:
                continue
            cfg = dict(sib.config_json or {})
            if cfg.get("is_primary"):
                cfg["is_primary"] = False
                sib.config_json = cfg

    def get_model(
        self, db: Session, connection_id: str, *, owner_user_id: str | None = None
    ) -> Connection:
        conn = db.get(Connection, connection_id)
        if conn is None or (owner_user_id is not None and conn.owner_user_id != owner_user_id):
            raise NotFoundError(f"Connection '{connection_id}' not found.")
        return conn

    def list_connections(
        self,
        db: Session,
        *,
        owner_user_id: str | None = None,
        workspace_id: str | None = None,
        provider_id: str | None = None,
        integration_type: str | None = None,
    ) -> list[ConnectionOut]:
        stmt = select(Connection).order_by(Connection.created_at)
        if owner_user_id is not None:
            stmt = stmt.where(Connection.owner_user_id == owner_user_id)
        if workspace_id:
            stmt = stmt.where(Connection.workspace_id == workspace_id)
        if provider_id:
            stmt = stmt.where(Connection.provider_id == provider_id)
        if integration_type:
            stmt = stmt.where(Connection.integration_type == integration_type)
        conns = list(db.scalars(stmt).all())
        counts = dict(
            db.execute(
                select(ToolCatalogEntry.connection_id, func.count(ToolCatalogEntry.id)).group_by(
                    ToolCatalogEntry.connection_id
                )
            ).all()
        )
        return [self._to_out(db, c, int(counts.get(c.id, 0))) for c in conns]

    def get_connection(
        self, db: Session, connection_id: str, *, owner_user_id: str | None = None
    ) -> ConnectionOut:
        return self._to_out(db, self.get_model(db, connection_id, owner_user_id=owner_user_id))

    async def create_connection(
        self,
        db: Session,
        payload: ConnectionCreate,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
        is_mock_override: bool | None = None,
    ) -> ConnectionOut:
        prov = self.providers.get_provider(db, payload.provider_id)
        if prov is None:
            raise NotFoundError(f"Provider '{payload.provider_id}' not found.")
        if prov.implementation_status == "planned":
            raise ValidationError(
                f"Provider '{prov.name}' is planned for a future phase and is not active yet. "
                "Use a Mock provider or External MCP connection during Phase 1."
            )
        ws = db.get(Workspace, payload.workspace_id)
        if ws is None or (owner_user_id is not None and ws.owner_user_id != owner_user_id):
            raise NotFoundError(f"Workspace '{payload.workspace_id}' not found.")

        dup_stmt = select(Connection).where(
            Connection.provider_id == payload.provider_id,
            Connection.account_alias == payload.account_alias,
        )
        if owner_user_id is not None:
            dup_stmt = dup_stmt.where(Connection.owner_user_id == owner_user_id)
        else:
            dup_stmt = dup_stmt.where(Connection.owner_user_id.is_(None))
        dup = db.scalar(dup_stmt)
        if dup is not None:
            raise ConflictError(
                f"A connection for provider '{payload.provider_id}' with alias '{payload.account_alias}' already exists."
            )

        conn_id = f"conn_{payload.provider_id}_{payload.account_alias}_{uuid.uuid4().hex[:6]}"
        cred_ref = build_credential_ref(conn_id)
        transport = payload.transport_type or (
            "native" if prov.integration_type == "native" else "streamable_http" if get_settings().is_cloud else "stdio"
        )
        if get_settings().is_cloud and transport == "stdio":
            raise SecurityPolicyError(
                "Local stdio MCP servers are disabled in cloud mode for security. Use remote HTTPS Streamable HTTP."
            )
        config_json: dict[str, Any] = {}
        is_mock = is_mock_override if is_mock_override is not None else prov.is_mock
        if is_mock:
            auth_state: str = payload.mock_initial_auth_state
            status = "expired" if auth_state == "expired" else "healthy"
            health_msg = ""
        else:
            auth_state = "pending"
            status = "warning"
            health_msg = "Add your API token or sign in via OAuth, then click Test to verify."
        user_approved = payload.user_approved_command

        if prov.integration_type == "external_mcp":
            if transport == "streamable_http":
                if not payload.server_url:
                    raise ValidationError("server_url is required for Streamable HTTP MCP servers.")
                config_json["server_url"] = validate_remote_mcp_url(payload.server_url)
                user_approved = False
            elif transport == "stdio":
                if not payload.command:
                    raise ValidationError("command is required for stdio MCP servers.")
                # Validate syntax/shell-blocks even if user hasn't approved execution yet
                validate_local_stdio_command(
                    payload.command, payload.args, user_approved_command=True
                )
                config_json["command"] = payload.command
                config_json["args"] = list(payload.args)
                config_json["env_refs"] = dict(payload.env_refs)
                if not user_approved:
                    auth_state = "pending"
                    status = "warning"
                    health_msg = "Saved without running. Approve command execution to discover tools."
            else:
                raise ValidationError(f"Unsupported transport '{transport}' for external MCP.")

        if payload.credential_hint:
            config_json["credential_hint"] = payload.credential_hint
        if payload.activity_tags:
            config_json["activity_tags"] = list(
                dict.fromkeys(t.strip() for t in payload.activity_tags if t.strip())
            )
        if payload.is_primary:
            self._clear_sibling_primary(db, payload.provider_id, owner_user_id=owner_user_id)
            config_json["is_primary"] = True

        conn = Connection(
            id=conn_id,
            owner_user_id=owner_user_id,
            provider_id=prov.id,
            workspace_id=ws.id,
            display_name=payload.display_name.strip(),
            account_alias=payload.account_alias,
            account_identity=payload.account_identity.strip(),
            integration_type=prov.integration_type,
            transport_type=transport,
            credential_ref=cred_ref,
            auth_method=payload.auth_method or prov.auth_method,
            auth_state=auth_state,
            status=status,
            enabled=True,
            is_mock=is_mock,
            permission_mode=payload.permission_mode,
            granted_permissions=list(payload.granted_permissions),
            config_json=config_json,
            user_approved_command=user_approved,
            last_health_message=health_msg or (
                f"Synthetic mock connection ({auth_state})." if is_mock else "Created."
            ),
            last_successful_at=utcnow() if status == "healthy" else None,
        )
        db.add(conn)
        db.commit()
        db.refresh(conn)

        # Only store synthetic placeholder markers for isolated mock test connections.
        if is_mock:
            vault = get_vault()
            secret_payload = self.oauth.create_mock_credential_payload(
                provider_id=prov.id,
                account_alias=conn.account_alias,
                scopes=list(conn.granted_permissions),
                auth_state=auth_state,
            )
            vault.put(cred_ref, secret_payload)

        # Discover tools cleanly
        if prov.integration_type == "native":
            adapter = self.providers.get_adapter(prov.id)
            if adapter is not None:
                tools = adapter.discover_tools()
                self.discovery.sync_connection_tools(db, conn, tools)
        elif transport == "streamable_http" or (transport == "stdio" and user_approved):
            try:
                tools = await self.mcp_client.discover_tools(
                    transport_type=transport,
                    config_json=config_json,
                    user_approved_command=user_approved,
                )
                self.discovery.sync_connection_tools(db, conn, tools)
                conn.status = "healthy"
                conn.auth_state = "authorized"
                conn.last_health_message = f"Discovered {len(tools)} tool(s) via {transport}."
                conn.last_successful_at = utcnow()
            except Exception as exc:
                conn.status = "error"
                conn.auth_state = "error"
                conn.last_health_message = str(exc)
            db.commit()
            db.refresh(conn)

        self.logger.log(
            db,
            action="connection.create",
            status="success",
            actor=actor,
            connection_id=conn.id,
            connection_label=conn.display_name,
            workspace_id=conn.workspace_id,
            summary=f"Created {conn.provider_id} connection '{conn.display_name}' (alias={conn.account_alias}, mock={conn.is_mock}).",
        )
        return self._to_out(db, conn)

    def update_connection(
        self,
        db: Session,
        connection_id: str,
        payload: ConnectionUpdate,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
    ) -> ConnectionOut:
        conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        if payload.display_name is not None:
            conn.display_name = payload.display_name.strip()
        if payload.workspace_id is not None:
            ws = db.get(Workspace, payload.workspace_id)
            if ws is None or (owner_user_id is not None and ws.owner_user_id != owner_user_id):
                raise NotFoundError(f"Workspace '{payload.workspace_id}' not found.")
            conn.workspace_id = ws.id
        if payload.permission_mode is not None:
            conn.permission_mode = payload.permission_mode
        if payload.granted_permissions is not None:
            conn.granted_permissions = list(payload.granted_permissions)
        if payload.activity_tags is not None:
            cfg = dict(conn.config_json or {})
            cfg["activity_tags"] = list(
                dict.fromkeys(t.strip() for t in payload.activity_tags if t.strip())
            )
            conn.config_json = cfg
        if payload.is_primary is not None:
            if payload.is_primary:
                self._clear_sibling_primary(
                    db, conn.provider_id, owner_user_id=conn.owner_user_id, exclude_id=conn.id
                )
            cfg = dict(conn.config_json or {})
            cfg["is_primary"] = bool(payload.is_primary)
            conn.config_json = cfg
        if payload.enabled is not None:
            conn.enabled = payload.enabled
            if not payload.enabled:
                conn.status = "disabled"
            elif conn.auth_state in {"expired", "revoked"}:
                conn.status = "expired"
            elif conn.auth_state == "pending":
                conn.status = "warning"
            else:
                conn.status = "healthy"
        db.commit()
        db.refresh(conn)
        self.logger.log(
            db,
            action="connection.update",
            status="info",
            actor=actor,
            connection_id=conn.id,
            connection_label=conn.display_name,
            workspace_id=conn.workspace_id,
            summary=f"Updated connection '{conn.display_name}' (enabled={conn.enabled}, mode={conn.permission_mode}).",
        )
        return self._to_out(db, conn)

    def set_credential(
        self,
        db: Session,
        connection_id: str,
        token_or_key: str,
        *,
        owner_user_id: str | None = None,
        label: str = "manual_token",
        actor: str = "dashboard_user",
    ) -> ConnectionOut:
        """Store a user-supplied token/API key only in the active vault (never SQL/logs)."""
        conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        cleaned = token_or_key.strip()
        if len(cleaned) < 4:
            raise ValidationError("Credential must be at least 4 non-whitespace characters.")

        get_vault().put(
            conn.credential_ref,
            {
                "type": label.strip() or "manual_token",
                "secret": cleaned,
                "source": "user_manual",
                "updated_at": utcnow().isoformat(),
            },
        )
        cfg = dict(conn.config_json or {})
        cfg["credential_hint"] = f"OS vault · ••••{cleaned[-4:]}" if len(cleaned) >= 12 else "OS vault · stored"
        conn.config_json = cfg
        conn.updated_at = utcnow()
        db.commit()
        db.refresh(conn)

        self.logger.log(
            db,
            action="connection.credential.update",
            status="success",
            actor=actor,
            connection_id=conn.id,
            connection_label=conn.display_name,
            workspace_id=conn.workspace_id,
            summary=f"Updated credential for '{conn.display_name}' in OS Credential Vault.",
        )
        return self._to_out(db, conn)

    async def approve_command_and_discover(
        self,
        db: Session,
        connection_id: str,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
    ) -> ConnectionOut:
        conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        if get_settings().is_cloud:
            raise SecurityPolicyError("Local stdio commands are disabled in cloud mode.")
        if conn.transport_type != "stdio":
            raise ValidationError("Command approval applies only to stdio MCP connections.")
        conn.user_approved_command = True
        db.commit()
        return await self.refresh_tools(db, connection_id, owner_user_id=owner_user_id, actor=actor)

    async def refresh_tools(
        self,
        db: Session,
        connection_id: str,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
    ) -> ConnectionOut:
        conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        if conn.integration_type == "native":
            adapter = self.providers.get_adapter(conn.provider_id)
            if adapter is None:
                raise ValidationError(f"No native adapter registered for '{conn.provider_id}'.")
            tools = adapter.discover_tools()
            self.discovery.sync_connection_tools(db, conn, tools)
            conn.last_health_message = f"Refreshed {len(tools)} native tool(s)."
        else:
            if conn.transport_type == "stdio" and not conn.user_approved_command:
                raise SecurityPolicyError(
                    "Local stdio command must be explicitly approved before discovering tools."
                )
            tools = await self.mcp_client.discover_tools(
                transport_type=conn.transport_type,
                config_json=dict(conn.config_json or {}),
                user_approved_command=conn.user_approved_command,
                headers=build_mcp_auth_headers(conn.credential_ref),
            )
            self.discovery.sync_connection_tools(db, conn, tools)
            conn.auth_state = "authorized"
            conn.status = "healthy" if conn.enabled else "disabled"
            conn.last_successful_at = utcnow()
            conn.last_health_message = f"Discovered {len(tools)} tool(s) via {conn.transport_type}."
        db.commit()
        db.refresh(conn)
        self.logger.log(
            db,
            action="connection.discover_tools",
            status="success",
            actor=actor,
            connection_id=conn.id,
            connection_label=conn.display_name,
            workspace_id=conn.workspace_id,
            summary=conn.last_health_message,
        )
        return self._to_out(db, conn)

    async def reconnect_connection(
        self,
        db: Session,
        connection_id: str,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
    ) -> ConnectionOut:
        conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        if conn.is_mock:
            vault = get_vault()
            vault.put(
                conn.credential_ref,
                self.oauth.create_mock_credential_payload(
                    provider_id=conn.provider_id,
                    account_alias=conn.account_alias,
                    scopes=list(conn.granted_permissions or []),
                    auth_state="authorized",
                ),
            )
            conn.auth_state = "authorized"
            conn.status = "healthy" if conn.enabled else "disabled"
            conn.last_successful_at = utcnow()
            conn.last_health_message = "Reconnected mock test authorization."
            db.commit()
            db.refresh(conn)
        elif conn.integration_type == "native":
            adapter = self.providers.get_adapter(conn.provider_id)
            if adapter is None:
                raise ValidationError(f"No native adapter registered for '{conn.provider_id}'.")
            res = await adapter.health_check(
                connection_id=conn.id,
                account_alias=conn.account_alias,
                account_identity=conn.account_identity,
                auth_state=conn.auth_state,
                has_credential=get_vault().exists(conn.credential_ref),
            )
            conn.auth_state = res.auth_state
            conn.status = res.status if conn.enabled else "disabled"
            conn.last_health_message = res.message
            if res.healthy:
                conn.last_successful_at = utcnow()
            db.commit()
            db.refresh(conn)
        else:
            await self.refresh_tools(db, connection_id, owner_user_id=owner_user_id, actor=actor)
            conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        self.logger.log(
            db,
            action="connection.reconnect",
            status="success",
            actor=actor,
            connection_id=conn.id,
            connection_label=conn.display_name,
            workspace_id=conn.workspace_id,
            summary=f"Reconnected '{conn.display_name}'.",
        )
        return self._to_out(db, conn)

    def remove_connection(
        self,
        db: Session,
        connection_id: str,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
    ) -> None:
        conn = self.get_model(db, connection_id, owner_user_id=owner_user_id)
        label = conn.display_name
        ws_id = conn.workspace_id
        cred_ref = conn.credential_ref
        # Remove only this connection's vault secret so other accounts remain untouched
        get_vault().delete(cred_ref)
        db.delete(conn)
        db.commit()
        self.logger.log(
            db,
            action="connection.remove",
            status="info",
            actor=actor,
            connection_id=connection_id,
            connection_label=label,
            workspace_id=ws_id,
            summary=f"Removed connection '{label}' and deleted its vault credential reference.",
        )

    async def import_custom_mcp(
        self,
        db: Session,
        req: CustomMcpImportRequest,
        *,
        owner_user_id: str | None = None,
        actor: str = "dashboard_user",
    ) -> dict[str, Any]:
        previews = self.mcp_client.parse_mcp_json_config(req.json_config)
        if req.dry_run:
            return {
                "dry_run": True,
                "servers": [p.model_dump() for p in previews],
                "imported": [],
            }

        imported: list[ConnectionOut] = []
        errors: list[dict[str, str]] = []
        for preview in previews:
            if not preview.valid:
                errors.append({"name": preview.name, "error": preview.error or "Invalid entry"})
                continue
            try:
                created = await self.create_connection(
                    db,
                    ConnectionCreate(
                        provider_id="custom_mcp",
                        workspace_id=req.workspace_id,
                        display_name=preview.name,
                        account_alias=preview.account_alias,
                        permission_mode=req.permission_mode,
                        granted_permissions=["read"],
                        transport_type=preview.transport_type,
                        auth_method="custom_mcp",
                        server_url=preview.server_url,
                        command=preview.command,
                        args=preview.args,
                        env_refs=preview.env_refs,
                        user_approved_command=req.user_approved_command,
                    ),
                    owner_user_id=owner_user_id,
                    actor=actor,
                    is_mock_override=False,
                )
                imported.append(created)
            except Exception as exc:
                errors.append({"name": preview.name, "error": str(exc)})
        return {
            "dry_run": False,
            "servers": [p.model_dump() for p in previews],
            "imported": [c.model_dump(mode="json") for c in imported],
            "errors": errors,
        }
