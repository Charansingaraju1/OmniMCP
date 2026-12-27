"""SQLAlchemy ORM models for RelayVault.

SECURITY INVARIANT: No plaintext access tokens, refresh tokens, passwords,
OTPs, or API keys are ever stored in any column of this database.
Only `credential_ref` pointers into the OS Credential Vault are persisted.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    """Return naive UTC timestamp for consistent SQLite storage/comparison."""
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class EncryptedSecret(Base):
    """Fernet-encrypted secret payloads used only in cloud db_encrypted vault mode."""

    __tablename__ = "encrypted_secrets"

    credential_ref: Mapped[str] = mapped_column(String(255), primary_key=True)
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_user_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    color: Mapped[str] = mapped_column(String(32), default="slate", nullable=False)
    # Workspace-level permission defaults: read_only | approval_required
    default_write_policy: Mapped[str] = mapped_column(
        String(32), default="approval_required", nullable=False
    )
    allowed_risk_levels: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["read", "write", "sensitive"], nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    connections: Mapped[list[Connection]] = relationship(back_populates="workspace")


class ProviderRecord(Base):
    __tablename__ = "providers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    integration_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # native | external_mcp | custom_mcp
    # working_mock | working_native | working_mcp | planned
    implementation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    auth_method: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    capabilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    rate_limit_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_multi_account: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    docs_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class Connection(Base):
    __tablename__ = "connections"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_user_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    provider_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("providers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    workspace_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    account_alias: Mapped[str] = mapped_column(String(64), nullable=False)
    account_identity: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    integration_type: Mapped[str] = mapped_column(String(32), nullable=False)  # native | external_mcp
    transport_type: Mapped[str] = mapped_column(
        String(32), default="native", nullable=False
    )  # native | stdio | streamable_http
    # Pointer into OS Credential Vault ONLY — never raw secrets!
    credential_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    auth_method: Mapped[str] = mapped_column(String(64), default="mock_oauth", nullable=False)
    auth_state: Mapped[str] = mapped_column(
        String(32), default="authorized", nullable=False
    )  # authorized | expired | revoked | pending | error
    status: Mapped[str] = mapped_column(
        String(32), default="healthy", nullable=False
    )  # healthy | warning | expired | error | disabled
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    permission_mode: Mapped[str] = mapped_column(
        String(32), default="read_only", nullable=False
    )  # read_only | approval_required
    granted_permissions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # Non-secret configuration (e.g., server_url, command, args, env_refs, oauth metadata)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    user_approved_command: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_health_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )
    last_successful_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    workspace: Mapped[Workspace] = relationship(back_populates="connections")
    provider: Mapped[ProviderRecord] = relationship()
    tools: Mapped[list[ToolCatalogEntry]] = relationship(
        back_populates="connection", cascade="all, delete-orphan"
    )
    approvals: Mapped[list[ApprovalRequest]] = relationship(
        back_populates="connection", cascade="all, delete-orphan"
    )


class ToolCatalogEntry(Base):
    __tablename__ = "tool_catalog"
    __table_args__ = (
        UniqueConstraint("connection_id", "raw_tool_name", name="uq_conn_raw_tool"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    connection_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("connections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    namespaced_name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    input_schema: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    # read | write | sensitive | destructive
    risk_level: Mapped[str] = mapped_column(String(32), default="read", nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    connection: Mapped[Connection] = relationship(back_populates="tools")


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    connection_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("connections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connection_label: Mapped[str] = mapped_column(String(160), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    redacted_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    params_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requested_by: Mapped[str] = mapped_column(String(64), default="mcp_client", nullable=False)
    # pending | approved | denied | consumed | expired
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    connection: Mapped[Connection] = relationship(back_populates="approvals")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    connection_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    connection_label: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    workspace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tool_name: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # success | blocked | error | info
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class UsageRecord(Base):
    __tablename__ = "usage_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    connection_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # ok | error | blocked
    estimated_units: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )
