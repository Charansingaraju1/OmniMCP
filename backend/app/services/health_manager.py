"""Connection health manager ensuring one failing account never breaks others."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Connection, utcnow
from app.services.activity_logger import ActivityLogger
from app.services.credential_vault import get_vault
from app.services.mcp_client_manager import MCPClientManager, build_mcp_auth_headers
from app.services.provider_registry import ProviderRegistry


class ConnectionHealthManager:
    """Runs independent health checks for native adapters and external MCP servers."""

    def __init__(
        self,
        provider_registry: ProviderRegistry | None = None,
        mcp_client: MCPClientManager | None = None,
        activity_logger: ActivityLogger | None = None,
    ) -> None:
        self.providers = provider_registry or ProviderRegistry()
        self.mcp_client = mcp_client or MCPClientManager()
        self.logger = activity_logger or ActivityLogger()

    async def check_connection(
        self, db: Session, conn: Connection, *, actor: str = "health_check"
    ) -> dict[str, object]:
        if not conn.enabled:
            conn.status = "disabled"
            conn.last_health_message = "Connection is disabled."
            db.commit()
            return {
                "connection_id": conn.id,
                "healthy": False,
                "status": "disabled",
                "auth_state": conn.auth_state,
                "message": conn.last_health_message,
            }

        vault = get_vault()
        has_cred = vault.exists(conn.credential_ref)

        if conn.integration_type == "native":
            adapter = self.providers.get_adapter(conn.provider_id)
            if adapter is None:
                conn.status = "error"
                conn.last_health_message = f"Adapter '{conn.provider_id}' not registered."
                db.commit()
                return {
                    "connection_id": conn.id,
                    "healthy": False,
                    "status": "error",
                    "auth_state": conn.auth_state,
                    "message": conn.last_health_message,
                }
            res = await adapter.health_check(
                connection_id=conn.id,
                account_alias=conn.account_alias,
                account_identity=conn.account_identity,
                auth_state=conn.auth_state,
                has_credential=has_cred,
            )
        else:
            res = await self.mcp_client.health_check(
                transport_type=conn.transport_type,
                config_json=dict(conn.config_json or {}),
                user_approved_command=conn.user_approved_command,
                headers=build_mcp_auth_headers(conn.credential_ref),
            )

        conn.auth_state = res.auth_state
        conn.status = res.status
        conn.last_health_message = res.message
        if res.healthy:
            conn.last_successful_at = utcnow()
        db.commit()
        db.refresh(conn)

        self.logger.log(
            db,
            action="connection.health_check",
            status="success" if res.healthy else "error",
            actor=actor,
            connection_id=conn.id,
            connection_label=conn.display_name,
            workspace_id=conn.workspace_id,
            summary=res.message,
        )
        return {
            "connection_id": conn.id,
            "healthy": res.healthy,
            "status": res.status,
            "auth_state": res.auth_state,
            "message": res.message,
        }

    async def check_all(self, db: Session) -> list[dict[str, object]]:
        conns = list(db.scalars(select(Connection)).all())
        results: list[dict[str, object]] = []
        for conn in conns:
            results.append(await self.check_connection(db, conn, actor="health_sweep"))
        return results
