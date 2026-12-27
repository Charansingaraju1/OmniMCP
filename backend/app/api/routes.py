"""All REST endpoints for RelayVault (local-first single-user & cloud multi-user)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError, PermissionDeniedError
from app.db.base import get_db
from app.db.models import (
    ApprovalRequest,
    Connection,
    ToolCatalogEntry,
    User,
    Workspace,
    utcnow,
)
from app.schemas.api import (
    ActivityLogOut,
    ApprovalDecisionRequest,
    ApprovalOut,
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthTokenResponse,
    ConnectionCreate,
    ConnectionCredentialUpdate,
    ConnectionOut,
    ConnectionUpdate,
    CustomMcpImportRequest,
    DesktopPreferences,
    DesktopPreferencesUpdate,
    OverviewOut,
    ProviderOut,
    ToolInvokeRequest,
    ToolOut,
    UsageSummaryOut,
    UserOut,
    WorkspaceCreate,
    WorkspaceOut,
    WorkspaceUpdate,
)
from app.services.activity_logger import ActivityLogger
from app.services.auth_service import authenticate_user, get_optional_user, register_user
from app.services.config_manager import ConfigurationManager
from app.services.connection_registry import ConnectionRegistry
from app.services.credential_vault import get_vault
from app.services.desktop_service import DesktopPreferencesService
from app.services.health_manager import ConnectionHealthManager
from app.services.lifecycle import get_gateway_status
from app.services.oauth_manager import OAuthManager
from app.services.permission_engine import PermissionEngine
from app.services.provider_registry import ProviderRegistry
from app.services.tool_router import ToolRouter
from app.services.usage_tracker import UsageTracker
from app.services.workflows import ACTIVITY_TAGS, build_workflows_status
from app.services.workspace_manager import WorkspaceManager

router = APIRouter(prefix="/api")

_providers = ProviderRegistry()
_workspaces = WorkspaceManager()
_connections = ConnectionRegistry(provider_registry=_providers)
_health = ConnectionHealthManager(provider_registry=_providers)
_permissions = PermissionEngine()
_logs = ActivityLogger()
_usage = UsageTracker()
_router = ToolRouter(provider_registry=_providers, permission_engine=_permissions)
_config_mgr = ConfigurationManager()
_oauth = OAuthManager()
_desktop = DesktopPreferencesService()


def _uid(user: User | None) -> str | None:
    return user.id if user is not None else None


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id, email=user.email, display_name=user.display_name, created_at=user.created_at
    )


def _owned_connection_ids(db: Session, owner_user_id: str | None) -> set[str] | None:
    if owner_user_id is None:
        return None
    return set(
        db.scalars(select(Connection.id).where(Connection.owner_user_id == owner_user_id)).all()
    )


def _approval_out(req: ApprovalRequest) -> ApprovalOut:
    return ApprovalOut(
        id=req.id,
        connection_id=req.connection_id,
        connection_label=req.connection_label,
        tool_name=req.tool_name,
        risk_level=req.risk_level,
        redacted_params=dict(req.redacted_params or {}),
        params_hash=req.params_hash,
        reason=req.reason,
        requested_by=req.requested_by,
        status=req.status,
        created_at=req.created_at,
        decided_at=req.decided_at,
        expires_at=req.expires_at,
    )


def _log_out(entry: Any) -> ActivityLogOut:
    return ActivityLogOut(
        id=entry.id,
        timestamp=entry.timestamp,
        actor=entry.actor,
        action=entry.action,
        connection_id=entry.connection_id,
        connection_label=entry.connection_label,
        workspace_id=entry.workspace_id,
        tool_name=entry.tool_name,
        status=entry.status,
        summary=entry.summary,
        metadata_json=dict(entry.metadata_json or {}),
    )


@router.get("/health")
def api_health() -> dict[str, Any]:
    settings = get_settings()
    vault = get_vault()
    return {
        "status": "ok",
        "service": "OmniMCP",
        "deploy_mode": settings.deploy_mode,
        "auth_required": settings.auth_enforced,
        "vault_backend": vault.backend_name,
    }


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=201)
def auth_register(payload: AuthRegisterRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    user, token = register_user(
        db, email=payload.email, password=payload.password, display_name=payload.display_name
    )
    # Give every new cloud user a default Personal workspace automatically
    _workspaces.create_workspace(
        db, WorkspaceCreate(name="Personal", description="Default personal accounts"), owner_user_id=user.id
    )
    return AuthTokenResponse(access_token=token, user=_user_out(user))


@router.post("/auth/login", response_model=AuthTokenResponse)
def auth_login(payload: AuthLoginRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    user, token = authenticate_user(db, email=payload.email, password=payload.password)
    return AuthTokenResponse(access_token=token, user=_user_out(user))


@router.get("/auth/me", response_model=UserOut)
def auth_me(user: User | None = Depends(get_optional_user)) -> UserOut:
    if user is None:
        raise PermissionDeniedError("Sign in required to inspect account profile.")
    return _user_out(user)


@router.get("/overview", response_model=OverviewOut)
def get_overview(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> OverviewOut:
    owner_id = _uid(user)
    _permissions.expire_stale_approvals(db)
    conn_stmt = select(Connection)
    ws_stmt = select(func.count(Workspace.id))
    if owner_id is not None:
        conn_stmt = conn_stmt.where(Connection.owner_user_id == owner_id)
        ws_stmt = ws_stmt.where(Workspace.owner_user_id == owner_id)
    conns = list(db.scalars(conn_stmt).all())
    owned_ids = {c.id for c in conns} if owner_id is not None else None
    ws_count = int(db.scalar(ws_stmt) or 0)

    tool_stmt = select(func.count(ToolCatalogEntry.id)).where(ToolCatalogEntry.enabled.is_(True))
    apr_stmt = select(func.count(ApprovalRequest.id)).where(ApprovalRequest.status == "pending")
    if owned_ids is not None:
        tool_stmt = tool_stmt.where(ToolCatalogEntry.connection_id.in_(owned_ids)) if owned_ids else select(func.count(ToolCatalogEntry.id)).where(ToolCatalogEntry.id == "__none__")
        apr_stmt = apr_stmt.where(ApprovalRequest.connection_id.in_(owned_ids)) if owned_ids else select(func.count(ApprovalRequest.id)).where(ApprovalRequest.id == "__none__")

    tool_count = int(db.scalar(tool_stmt) or 0)
    pending_apr = int(db.scalar(apr_stmt) or 0)
    usage = _usage.summary(db, connection_ids=owned_ids)
    recent_logs = _logs.list_logs(db, limit=12)
    if owned_ids is not None:
        recent_logs = [x for x in recent_logs if x.connection_id in owned_ids]
    by_provider = usage["by_provider"]
    total_calls = usage["total_calls"]

    return OverviewOut(
        total_connections=len(conns),
        connected_providers=len({c.provider_id for c in conns}),
        active_workspaces=ws_count,
        healthy_connections=sum(1 for c in conns if c.enabled and c.status == "healthy"),
        attention_connections=sum(
            1 for c in conns if c.enabled and c.status in {"expired", "error", "warning"}
        ),
        disabled_connections=sum(1 for c in conns if not c.enabled or c.status == "disabled"),
        available_tools=tool_count,
        pending_approvals=pending_apr,
        total_recorded_calls=total_calls,
        mock_connections=sum(1 for c in conns if c.is_mock),
        vault_backend=get_vault().backend_name,
        recent_activity=[_log_out(x) for x in recent_logs],
        usage_by_provider=by_provider,
    )


@router.get("/providers", response_model=list[ProviderOut])
def list_providers(
    db: Session = Depends(get_db),
    _user: User | None = Depends(get_optional_user),
) -> list[ProviderOut]:
    return _providers.list_providers(db)


@router.get("/workspaces", response_model=list[WorkspaceOut])
def list_workspaces(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[WorkspaceOut]:
    return _workspaces.list_workspaces(db, owner_user_id=_uid(user))


@router.post("/workspaces", response_model=WorkspaceOut, status_code=201)
def create_workspace(
    payload: WorkspaceCreate,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> WorkspaceOut:
    ws = _workspaces.create_workspace(db, payload, owner_user_id=_uid(user))
    _logs.log(
        db,
        action="workspace.create",
        status="success",
        actor=user.email if user else "dashboard_user",
        workspace_id=ws.id,
        summary=f"Created workspace '{ws.name}'.",
    )
    return ws


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceOut)
def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> WorkspaceOut:
    ws = _workspaces.update_workspace(db, workspace_id, payload, owner_user_id=_uid(user))
    _logs.log(
        db,
        action="workspace.update",
        status="info",
        actor=user.email if user else "dashboard_user",
        workspace_id=ws.id,
        summary=f"Updated workspace '{ws.name}' (write_policy={ws.default_write_policy}).",
    )
    return ws


@router.delete("/workspaces/{workspace_id}")
def delete_workspace(
    workspace_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    _workspaces.delete_workspace(db, workspace_id, owner_user_id=_uid(user))
    _logs.log(
        db,
        action="workspace.delete",
        status="info",
        actor=user.email if user else "dashboard_user",
        workspace_id=workspace_id,
        summary=f"Deleted workspace '{workspace_id}'.",
    )
    return {"deleted": True, "workspace_id": workspace_id}


@router.get("/connections", response_model=list[ConnectionOut])
def list_connections(
    workspace_id: str | None = Query(default=None),
    provider_id: str | None = Query(default=None),
    integration_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[ConnectionOut]:
    return _connections.list_connections(
        db,
        owner_user_id=_uid(user),
        workspace_id=workspace_id,
        provider_id=provider_id,
        integration_type=integration_type,
    )


@router.get("/connections/{connection_id}", response_model=ConnectionOut)
def get_connection(
    connection_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return _connections.get_connection(db, connection_id, owner_user_id=_uid(user))


@router.post("/connections", response_model=ConnectionOut, status_code=201)
async def create_connection(
    payload: ConnectionCreate,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return await _connections.create_connection(db, payload, owner_user_id=_uid(user))


@router.patch("/connections/{connection_id}", response_model=ConnectionOut)
def update_connection(
    connection_id: str,
    payload: ConnectionUpdate,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return _connections.update_connection(db, connection_id, payload, owner_user_id=_uid(user))


@router.post("/connections/{connection_id}/credential", response_model=ConnectionOut)
def set_connection_credential(
    connection_id: str,
    payload: ConnectionCredentialUpdate,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return _connections.set_credential(
        db, connection_id, payload.token_or_key, owner_user_id=_uid(user), label=payload.label
    )


@router.delete("/connections/{connection_id}")
def remove_connection(
    connection_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    _connections.remove_connection(db, connection_id, owner_user_id=_uid(user))
    return {"deleted": True, "connection_id": connection_id}


@router.post("/connections/{connection_id}/test")
async def test_connection(
    connection_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    conn = _connections.get_model(db, connection_id, owner_user_id=_uid(user))
    return await _health.check_connection(db, conn, actor=user.email if user else "dashboard_user")


@router.post("/connections/{connection_id}/reconnect", response_model=ConnectionOut)
async def reconnect_connection(
    connection_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return await _connections.reconnect_connection(db, connection_id, owner_user_id=_uid(user))


@router.post("/connections/{connection_id}/discover-tools", response_model=ConnectionOut)
async def discover_connection_tools(
    connection_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return await _connections.refresh_tools(db, connection_id, owner_user_id=_uid(user))


@router.post("/connections/{connection_id}/approve-command", response_model=ConnectionOut)
async def approve_command(
    connection_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ConnectionOut:
    return await _connections.approve_command_and_discover(
        db, connection_id, owner_user_id=_uid(user)
    )


@router.get("/oauth/google/start")
def start_google_oauth(
    connection_id: str = Query(...),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, str]:
    conn = _connections.get_model(db, connection_id, owner_user_id=_uid(user))
    return _oauth.build_google_auth_url(connection_id=conn.id, provider_id=conn.provider_id)


@router.get("/oauth/google/callback")
async def google_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    conn_id, tokens, verified_email = await _oauth.exchange_google_callback(code=code, state=state)
    conn = _connections.get_model(db, conn_id)
    get_vault().put(conn.credential_ref, tokens)
    if verified_email:
        conn.account_identity = verified_email
    conn.auth_state = "authorized"
    conn.status = "healthy" if conn.enabled else "disabled"
    conn.last_successful_at = utcnow()
    conn.last_health_message = (
        f"Authorized via Google OAuth ({verified_email})." if verified_email else "Authorized via Google OAuth."
    )
    db.commit()
    _logs.log(
        db,
        action="oauth.google.callback",
        status="success",
        actor="oauth_callback",
        connection_id=conn.id,
        connection_label=conn.display_name,
        workspace_id=conn.workspace_id,
        summary=conn.last_health_message,
    )
    return RedirectResponse(url="/", status_code=302)


@router.post("/connections/health-check-all")
async def health_check_all(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[dict[str, Any]]:
    owner_id = _uid(user)
    if owner_id is None:
        return await _health.check_all(db)
    conns = list(db.scalars(select(Connection).where(Connection.owner_user_id == owner_id)).all())
    return [await _health.check_connection(db, c, actor=user.email if user else "dashboard_user") for c in conns]


@router.post("/mcp/import")
async def import_custom_mcp(
    payload: CustomMcpImportRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    return await _connections.import_custom_mcp(db, payload, owner_user_id=_uid(user))


@router.get("/mcp/setup")
def get_mcp_setup(_user: User | None = Depends(get_optional_user)) -> dict[str, Any]:
    return _config_mgr.get_mcp_setup_info()


@router.get("/mcp/presets")
def get_mcp_presets() -> dict[str, str]:
    from app.providers.registry_loader import OFFICIAL_MCP_PRESETS

    return dict(OFFICIAL_MCP_PRESETS)


@router.post("/mcp/quick-connect")
async def quick_connect_mcp(
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Single-box MCP setup: paste a remote URL or mcpServers JSON + optional Bearer token."""
    from urllib.parse import urlparse

    from app.core.errors import ValidationError

    raw_input = str(payload.get("input", "")).strip()
    custom_name = str(payload.get("name", "")).strip()
    token = str(payload.get("token", "")).strip()
    approve_cmd = bool(payload.get("user_approved_command", False))
    owner_id = _uid(user)

    if not raw_input:
        raise ValidationError("Paste an MCP server URL (https://...) or JSON snippet.")

    # Auto-pick existing Default workspace (or first workspace for this owner)
    ws_list = _workspaces.list_workspaces(db, owner_user_id=owner_id)
    if not ws_list:
        default_ws = _workspaces.create_workspace(
            db, WorkspaceCreate(name="Default", description="Default internal grouping"), owner_user_id=owner_id
        )
        ws_id = default_ws.id
    else:
        ws_id = ws_list[0].id

    # Branch 1: JSON snippet
    if raw_input.startswith("{"):
        res = await _connections.import_custom_mcp(
            db,
            CustomMcpImportRequest(
                json_config=raw_input,
                workspace_id=ws_id,
                permission_mode="read_only",
                user_approved_command=approve_cmd,
                dry_run=False,
            ),
            owner_user_id=owner_id,
        )
        if token and res.get("imported"):
            for imp in res["imported"]:
                cid = str(imp["id"])
                _connections.set_credential(db, cid, token, owner_user_id=owner_id)
                await _connections.refresh_tools(db, cid, owner_user_id=owner_id)
        return {"mode": "json", **res}

    # Branch 2: Direct URL (auto-derive friendly name & alias from hostname)
    parsed = urlparse(raw_input)
    host = (parsed.hostname or "mcp_server").lower()
    short_host = host.replace("api.", "").replace("mcp.", "").split(".")[0] or "mcp"
    label = custom_name or f"{short_host.capitalize()} MCP"
    base_alias = "".join(ch if ch.isalnum() else "_" for ch in short_host).strip("_") or "mcp"
    existing_aliases = {
        c.account_alias
        for c in _connections.list_connections(db, owner_user_id=owner_id, provider_id="custom_mcp")
    }
    alias = base_alias
    n = 2
    while alias in existing_aliases:
        alias = f"{base_alias}_{n}"
        n += 1

    created = await _connections.create_connection(
        db,
        ConnectionCreate(
            provider_id="custom_mcp",
            workspace_id=ws_id,
            display_name=label,
            account_alias=alias,
            account_identity=host,
            transport_type="streamable_http",
            server_url=raw_input,
            permission_mode="read_only",
            granted_permissions=["read"],
        ),
        owner_user_id=owner_id,
    )
    if token:
        _connections.set_credential(db, created.id, token, owner_user_id=owner_id)
        try:
            created = await _connections.refresh_tools(db, created.id, owner_user_id=owner_id)
        except Exception:
            created = _connections.get_connection(db, created.id, owner_user_id=owner_id)
    return {"mode": "url", "connection": created.model_dump(mode="json")}


@router.post("/mcp/install/{client_id}")
def install_ai_client(
    client_id: str,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Explicit opt-in 1-click install of OmniMCP into a local AI client config file."""
    result = _config_mgr.install_client_config(
        client_id,
        mode=str(payload.get("mode", "stdio")),
        confirm=bool(payload.get("confirm", False)),
    )
    _logs.log(
        db,
        action="mcp.client.install",
        status="success",
        actor="dashboard_user",
        summary=f"Configured OmniMCP in {client_id} ({result['path']}).",
    )
    return result


@router.get("/workflows")
def get_workflows(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    return {
        "activity_tags": ACTIVITY_TAGS,
        "workflows": build_workflows_status(db, owner_user_id=_uid(user)),
    }


@router.get("/tools", response_model=list[ToolOut])
def list_tools(
    workspace_id: str | None = Query(default=None),
    connection_id: str | None = Query(default=None),
    provider_id: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[ToolOut]:
    owner_id = _uid(user)
    stmt = (
        select(ToolCatalogEntry, Connection, Workspace)
        .join(Connection, ToolCatalogEntry.connection_id == Connection.id)
        .join(Workspace, Connection.workspace_id == Workspace.id)
        .order_by(ToolCatalogEntry.namespaced_name)
    )
    if owner_id is not None:
        stmt = stmt.where(Connection.owner_user_id == owner_id)
    if workspace_id:
        stmt = stmt.where(Connection.workspace_id == workspace_id)
    if connection_id:
        stmt = stmt.where(Connection.id == connection_id)
    if provider_id:
        stmt = stmt.where(Connection.provider_id == provider_id)
    rows = db.execute(stmt).all()
    needle = q.strip().lower() if q else ""
    out: list[ToolOut] = []
    for t, c, w in rows:
        if needle and (
            needle not in t.namespaced_name.lower()
            and needle not in t.raw_tool_name.lower()
            and needle not in t.description.lower()
            and needle not in c.display_name.lower()
        ):
            continue
        out.append(
            ToolOut(
                id=t.id,
                connection_id=c.id,
                connection_display_name=c.display_name,
                provider_id=c.provider_id,
                account_alias=c.account_alias,
                workspace_id=w.id,
                workspace_name=w.name,
                raw_tool_name=t.raw_tool_name,
                namespaced_name=t.namespaced_name,
                description=t.description,
                input_schema=dict(t.input_schema or {}),
                risk_level=t.risk_level,
                requires_approval=t.requires_approval,
                enabled=t.enabled,
                is_mock=c.is_mock,
                metadata_json=dict(t.metadata_json or {}),
                discovered_at=t.discovered_at,
            )
        )
    return out


@router.patch("/tools/{tool_id}/toggle")
def toggle_tool(
    tool_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    tool = db.get(ToolCatalogEntry, tool_id)
    if tool is None:
        raise NotFoundError(f"Tool '{tool_id}' not found.")
    _connections.get_model(db, tool.connection_id, owner_user_id=_uid(user))
    tool.enabled = not tool.enabled
    db.commit()
    return {"id": tool.id, "namespaced_name": tool.namespaced_name, "enabled": tool.enabled}


@router.post("/tools/invoke")
async def invoke_tool(
    payload: ToolInvokeRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    owner_id = _uid(user)
    if owner_id is not None:
        if not payload.connection_id:
            raise PermissionDeniedError("Explicit connection_id is required in cloud mode.")
        _connections.get_model(db, payload.connection_id, owner_user_id=owner_id)
    return await _router.invoke(
        db,
        tool_name=payload.tool_name,
        arguments=payload.arguments,
        connection_id=payload.connection_id,
        provider_id=payload.provider_id,
        account_alias=payload.account_alias,
        approval_id=payload.approval_id,
        actor=user.email if user else "dashboard_tester",
    )


@router.get("/approvals", response_model=list[ApprovalOut])
def list_approvals(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[ApprovalOut]:
    rows = _permissions.list_approvals(db, status=status)
    owned_ids = _owned_connection_ids(db, _uid(user))
    if owned_ids is not None:
        rows = [r for r in rows if r.connection_id in owned_ids]
    return [_approval_out(r) for r in rows]


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalOut)
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> ApprovalOut:
    existing = db.get(ApprovalRequest, approval_id)
    if existing is None:
        raise NotFoundError(f"Approval request '{approval_id}' not found.")
    _connections.get_model(db, existing.connection_id, owner_user_id=_uid(user))
    req = _permissions.decide(db, approval_id, payload.decision)
    _logs.log(
        db,
        action=f"approval.{payload.decision}",
        status="info" if payload.decision == "approved" else "blocked",
        actor=user.email if user else "human_dashboard",
        connection_id=req.connection_id,
        connection_label=req.connection_label,
        tool_name=req.tool_name,
        summary=f"Human {payload.decision} request {req.id} for '{req.tool_name}'. {payload.note}".strip(),
    )
    return _approval_out(req)


@router.get("/logs", response_model=list[ActivityLogOut])
def list_logs(
    limit: int = Query(default=100, ge=1, le=500),
    connection_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    action: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[ActivityLogOut]:
    rows = _logs.list_logs(
        db, limit=limit, connection_id=connection_id, status=status, action=action
    )
    owned_ids = _owned_connection_ids(db, _uid(user))
    if owned_ids is not None:
        rows = [r for r in rows if r.connection_id in owned_ids]
    return [_log_out(r) for r in rows]


@router.get("/usage", response_model=UsageSummaryOut)
def get_usage(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> UsageSummaryOut:
    owned_ids = _owned_connection_ids(db, _uid(user))
    return UsageSummaryOut(**_usage.summary(db, connection_ids=owned_ids))


@router.get("/settings")
def get_settings_info(_user: User | None = Depends(get_optional_user)) -> dict[str, Any]:
    settings = get_settings()
    vault = get_vault()
    return {
        "env": settings.env,
        "deploy_mode": settings.deploy_mode,
        "host": settings.host,
        "port": settings.port,
        "mcp_tool_mode": settings.mcp_tool_mode,
        "rate_limit_per_minute": settings.rate_limit_per_minute,
        "approval_ttl_minutes": settings.approval_ttl_minutes,
        "seed_demo_data": settings.seed_demo_data,
        "auth_token_configured": bool(settings.api_token),
        "vault_probe": vault.health_probe(),
        "oauth_readiness": _oauth.phase2_readiness(),
        "db_location": "postgresql (cloud)" if settings.db_url.startswith("postgres") else str(settings.db_file_path or settings.db_url),
    }


@router.get("/export/config")
def export_non_secret_config(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Export secret-free metadata backup scoped to the current user."""
    owner_id = _uid(user)
    workspaces = [w.model_dump(mode="json") for w in _workspaces.list_workspaces(db, owner_user_id=owner_id)]
    connections = [
        {
            "id": c.id,
            "provider_id": c.provider_id,
            "provider_name": c.provider_name,
            "workspace_id": c.workspace_id,
            "display_name": c.display_name,
            "account_alias": c.account_alias,
            "account_identity": c.account_identity,
            "integration_type": c.integration_type,
            "transport_type": c.transport_type,
            "auth_method": c.auth_method,
            "permission_mode": c.permission_mode,
            "granted_permissions": c.granted_permissions,
            "enabled": c.enabled,
            "is_mock": c.is_mock,
            "has_credential": c.has_credential,
        }
        for c in _connections.list_connections(db, owner_user_id=owner_id)
    ]
    return {
        "schema_version": "0.11.0",
        "service": "OmniMCP",
        "exported_at": utcnow().isoformat(),
        "contains_secrets": False,
        "workspaces": workspaces,
        "connections": connections,
        "desktop_preferences": _desktop.get(db).model_dump(mode="json"),
    }


@router.get("/desktop/preferences", response_model=DesktopPreferences)
def get_desktop_preferences(
    db: Session = Depends(get_db),
    _user: User | None = Depends(get_optional_user),
) -> DesktopPreferences:
    return _desktop.get(db)


@router.patch("/desktop/preferences", response_model=DesktopPreferences)
def update_desktop_preferences(
    payload: DesktopPreferencesUpdate,
    db: Session = Depends(get_db),
    _user: User | None = Depends(get_optional_user),
) -> DesktopPreferences:
    prefs = _desktop.update(db, payload)
    _logs.log(
        db,
        action="desktop.preferences.update",
        status="info",
        actor="dashboard_user",
        summary=(
            f"Updated desktop prefs (launcher={prefs.launcher_enabled}, "
            f"on_top={prefs.launcher_always_on_top}, startup={prefs.launch_on_startup})."
        ),
    )
    return prefs


@router.get("/desktop/status")
def get_desktop_status() -> dict[str, Any]:
    if get_settings().is_cloud:
        raise PermissionDeniedError("Desktop runtime status is disabled in cloud mode.")
    return get_gateway_status()


@router.post("/desktop/shutdown")
def request_graceful_shutdown(
    x_relayvault_confirm_quit: str | None = Header(default=None),
    x_omnimcp_confirm_quit: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Explicitly stop the local backend owned by this desktop instance."""
    if get_settings().is_cloud:
        raise PermissionDeniedError("Remote shutdown is disabled in cloud mode.")
    confirmed = (x_omnimcp_confirm_quit or "").lower() == "true" or (
        x_relayvault_confirm_quit or ""
    ).lower() == "true"
    if not confirmed:
        raise PermissionDeniedError(
            "Explicit header 'X-OmniMCP-Confirm-Quit: true' is required to stop OmniMCP."
        )
    import os
    import signal
    import threading

    _logs.log(
        db,
        action="desktop.shutdown",
        status="info",
        actor="desktop_controller",
        summary="Graceful shutdown requested by user.",
    )

    def _terminate_soon() -> None:
        import time

        time.sleep(0.35)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_terminate_soon, daemon=True).start()
    return {"shutting_down": True, "pid": os.getpid()}
