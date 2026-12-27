"""Pydantic DTOs for RelayVault REST API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    color: str = Field(default="indigo", max_length=32)
    default_write_policy: Literal["read_only", "approval_required"] = "approval_required"
    allowed_risk_levels: list[Literal["read", "write", "sensitive", "destructive"]] = Field(
        default_factory=lambda: ["read", "write", "sensitive"]  # type: ignore[arg-type]
    )


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    color: str | None = Field(default=None, max_length=32)
    default_write_policy: Literal["read_only", "approval_required"] | None = None
    allowed_risk_levels: list[Literal["read", "write", "sensitive", "destructive"]] | None = None


class WorkspaceOut(BaseModel):
    id: str
    name: str
    slug: str
    description: str
    color: str
    default_write_policy: str
    allowed_risk_levels: list[str]
    connection_count: int = 0
    tool_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProviderOut(BaseModel):
    id: str
    name: str
    category: str
    integration_type: str
    implementation_status: str
    auth_method: str
    description: str
    capabilities: list[str]
    rate_limit_note: str
    is_mock: bool
    supports_multi_account: bool
    docs_url: str
    connection_count: int = 0


class ConnectionCreate(BaseModel):
    provider_id: str = Field(min_length=1, max_length=64)
    workspace_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=160)
    account_alias: str = Field(min_length=1, max_length=64)
    account_identity: str = Field(default="", max_length=255)
    permission_mode: Literal["read_only", "approval_required"] = "read_only"
    granted_permissions: list[str] = Field(default_factory=lambda: ["read"])
    transport_type: Literal["native", "stdio", "streamable_http"] | None = None
    auth_method: str | None = None
    server_url: str | None = None
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env_refs: dict[str, str] = Field(default_factory=dict)
    credential_hint: str | None = None
    activity_tags: list[str] = Field(default_factory=list)
    is_primary: bool = False
    user_approved_command: bool = False
    mock_initial_auth_state: Literal["authorized", "expired"] = "authorized"

    @field_validator("account_alias")
    @classmethod
    def normalize_alias(cls, v: str) -> str:
        cleaned = v.strip().lower().replace(" ", "_")
        if not cleaned:
            raise ValueError("account_alias cannot be blank")
        return cleaned


class ConnectionUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    workspace_id: str | None = None
    permission_mode: Literal["read_only", "approval_required"] | None = None
    granted_permissions: list[str] | None = None
    activity_tags: list[str] | None = None
    is_primary: bool | None = None
    enabled: bool | None = None


class ConnectionCredentialUpdate(BaseModel):
    token_or_key: str = Field(min_length=4, max_length=4096)
    label: str = Field(default="manual_token", max_length=64)

    @field_validator("token_or_key")
    @classmethod
    def strip_secret(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 4:
            raise ValueError("Credential must be at least 4 non-whitespace characters.")
        return cleaned


class ConnectionOut(BaseModel):
    id: str
    provider_id: str
    provider_name: str
    workspace_id: str
    workspace_name: str
    display_name: str
    account_alias: str
    account_identity: str
    integration_type: str
    transport_type: str
    credential_ref: str
    has_credential: bool
    auth_method: str
    auth_state: str
    status: str
    enabled: bool
    is_mock: bool
    permission_mode: str
    granted_permissions: list[str]
    config_json: dict[str, Any]
    user_approved_command: bool
    last_health_message: str
    tool_count: int = 0
    created_at: datetime
    updated_at: datetime
    last_successful_at: datetime | None


class CustomMcpImportRequest(BaseModel):
    json_config: str = Field(min_length=2)
    workspace_id: str = Field(min_length=1, max_length=64)
    provider_name: str = Field(default="Custom MCP", min_length=1, max_length=64)
    permission_mode: Literal["read_only", "approval_required"] = "read_only"
    user_approved_command: bool = False
    dry_run: bool = False


class CustomMcpServerPreview(BaseModel):
    name: str
    account_alias: str
    transport_type: Literal["stdio", "streamable_http"]
    server_url: str | None = None
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env_refs: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    valid: bool = True
    error: str | None = None


class ToolOut(BaseModel):
    id: str
    connection_id: str
    connection_display_name: str
    provider_id: str
    account_alias: str
    workspace_id: str
    workspace_name: str
    raw_tool_name: str
    namespaced_name: str
    description: str
    input_schema: dict[str, Any]
    risk_level: str
    requires_approval: bool
    enabled: bool
    is_mock: bool
    metadata_json: dict[str, Any]
    discovered_at: datetime


class ToolInvokeRequest(BaseModel):
    connection_id: str | None = None
    provider_id: str | None = None
    account_alias: str | None = None
    tool_name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    approval_id: str | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "denied"]
    note: str = Field(default="", max_length=400)


class ApprovalOut(BaseModel):
    id: str
    connection_id: str
    connection_label: str
    tool_name: str
    risk_level: str
    redacted_params: dict[str, Any]
    params_hash: str
    reason: str
    requested_by: str
    status: str
    created_at: datetime
    decided_at: datetime | None
    expires_at: datetime


class ActivityLogOut(BaseModel):
    id: str
    timestamp: datetime
    actor: str
    action: str
    connection_id: str | None
    connection_label: str
    workspace_id: str | None
    tool_name: str
    status: str
    summary: str
    metadata_json: dict[str, Any]


class UsageSummaryOut(BaseModel):
    total_calls: int
    ok_calls: int
    error_calls: int
    blocked_calls: int
    avg_duration_ms: float
    by_connection: list[dict[str, Any]]
    by_provider: list[dict[str, Any]]
    by_workspace: list[dict[str, Any]]
    recent_calls: list[dict[str, Any]]


class OverviewOut(BaseModel):
    total_connections: int
    connected_providers: int
    active_workspaces: int
    healthy_connections: int
    attention_connections: int
    disabled_connections: int
    available_tools: int
    pending_approvals: int
    total_recorded_calls: int
    mock_connections: int
    vault_backend: str
    recent_activity: list[ActivityLogOut]
    usage_by_provider: list[dict[str, Any]]


class DesktopPreferences(BaseModel):
    launcher_enabled: bool = True
    launcher_always_on_top: bool = True
    launcher_x: int | None = None
    launcher_y: int | None = None
    launcher_snap_edge: Literal["none", "left", "right", "top", "bottom"] = "right"
    window_width: int = Field(default=1280, ge=800, le=5120)
    window_height: int = Field(default=840, ge=560, le=3200)
    window_maximized: bool = False
    launch_on_startup: bool = False
    start_minimized: bool = False
    close_to_background: bool = True
    reduced_motion: Literal["system", "on", "off"] = "system"
    map_node_positions: dict[str, dict[str, float]] = Field(default_factory=dict)


class DesktopPreferencesUpdate(BaseModel):
    launcher_enabled: bool | None = None
    launcher_always_on_top: bool | None = None
    launcher_x: int | None = None
    launcher_y: int | None = None
    launcher_snap_edge: Literal["none", "left", "right", "top", "bottom"] | None = None
    window_width: int | None = Field(default=None, ge=800, le=5120)
    window_height: int | None = Field(default=None, ge=560, le=3200)
    window_maximized: bool | None = None
    launch_on_startup: bool | None = None
    start_minimized: bool | None = None
    close_to_background: bool | None = None
    reduced_motion: Literal["system", "on", "off"] | None = None
    map_node_positions: dict[str, dict[str, float]] | None = None


class AuthRegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=256)
    display_name: str = Field(default="", max_length=120)


class AuthLoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut
