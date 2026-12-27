"""Initial RelayVault schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("color", sa.String(32), nullable=False, server_default="slate"),
        sa.Column("default_write_policy", sa.String(32), nullable=False, server_default="approval_required"),
        sa.Column("allowed_risk_levels", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "providers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("integration_type", sa.String(32), nullable=False),
        sa.Column("implementation_status", sa.String(32), nullable=False),
        sa.Column("auth_method", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("rate_limit_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("supports_multi_account", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("docs_url", sa.String(255), nullable=False, server_default=""),
    )

    op.create_table(
        "connections",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("provider_id", sa.String(64), sa.ForeignKey("providers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("workspace_id", sa.String(64), sa.ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("account_alias", sa.String(64), nullable=False),
        sa.Column("account_identity", sa.String(255), nullable=False, server_default=""),
        sa.Column("integration_type", sa.String(32), nullable=False),
        sa.Column("transport_type", sa.String(32), nullable=False, server_default="native"),
        sa.Column("credential_ref", sa.String(255), nullable=False),
        sa.Column("auth_method", sa.String(64), nullable=False, server_default="mock_oauth"),
        sa.Column("auth_state", sa.String(32), nullable=False, server_default="authorized"),
        sa.Column("status", sa.String(32), nullable=False, server_default="healthy"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("permission_mode", sa.String(32), nullable=False, server_default="read_only"),
        sa.Column("granted_permissions", sa.JSON(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("user_approved_command", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_health_message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_successful_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("provider_id", "account_alias", name="uq_provider_alias"),
    )
    op.create_index("ix_connections_provider_id", "connections", ["provider_id"])
    op.create_index("ix_connections_workspace_id", "connections", ["workspace_id"])

    op.create_table(
        "tool_catalog",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("connection_id", sa.String(64), sa.ForeignKey("connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_tool_name", sa.String(128), nullable=False),
        sa.Column("namespaced_name", sa.String(64), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("input_schema", sa.JSON(), nullable=False),
        sa.Column("risk_level", sa.String(32), nullable=False, server_default="read"),
        sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("discovered_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("connection_id", "raw_tool_name", name="uq_conn_raw_tool"),
    )
    op.create_index("ix_tool_catalog_connection_id", "tool_catalog", ["connection_id"])
    op.create_index("ix_tool_catalog_namespaced_name", "tool_catalog", ["namespaced_name"], unique=True)

    op.create_table(
        "approval_requests",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("connection_id", sa.String(64), sa.ForeignKey("connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_label", sa.String(160), nullable=False),
        sa.Column("tool_name", sa.String(128), nullable=False),
        sa.Column("risk_level", sa.String(32), nullable=False),
        sa.Column("redacted_params", sa.JSON(), nullable=False),
        sa.Column("params_hash", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("requested_by", sa.String(64), nullable=False, server_default="mcp_client"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_approval_requests_connection_id", "approval_requests", ["connection_id"])
    op.create_index("ix_approval_requests_params_hash", "approval_requests", ["params_hash"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])

    op.create_table(
        "activity_logs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False, server_default="system"),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("connection_id", sa.String(64), nullable=True),
        sa.Column("connection_label", sa.String(160), nullable=False, server_default=""),
        sa.Column("workspace_id", sa.String(64), nullable=True),
        sa.Column("tool_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
    )
    op.create_index("ix_activity_logs_timestamp", "activity_logs", ["timestamp"])
    op.create_index("ix_activity_logs_action", "activity_logs", ["action"])
    op.create_index("ix_activity_logs_connection_id", "activity_logs", ["connection_id"])

    op.create_table(
        "usage_records",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("connection_id", sa.String(64), nullable=False),
        sa.Column("provider_id", sa.String(64), nullable=False),
        sa.Column("workspace_id", sa.String(64), nullable=False),
        sa.Column("tool_name", sa.String(128), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("estimated_units", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index("ix_usage_records_timestamp", "usage_records", ["timestamp"])
    op.create_index("ix_usage_records_connection_id", "usage_records", ["connection_id"])
    op.create_index("ix_usage_records_provider_id", "usage_records", ["provider_id"])
    op.create_index("ix_usage_records_workspace_id", "usage_records", ["workspace_id"])

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
    op.drop_table("usage_records")
    op.drop_table("activity_logs")
    op.drop_table("approval_requests")
    op.drop_table("tool_catalog")
    op.drop_table("connections")
    op.drop_table("providers")
    op.drop_table("workspaces")
