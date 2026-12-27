"""Add cloud multi-user auth (users), encrypted_secrets vault, and tenant owner_user_id."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0002_cloud_auth_and_vault"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "encrypted_secrets",
        sa.Column("credential_ref", sa.String(length=255), primary_key=True),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE workspaces DROP CONSTRAINT IF EXISTS workspaces_name_key")
        op.execute("ALTER TABLE workspaces DROP CONSTRAINT IF EXISTS workspaces_slug_key")
        op.execute("ALTER TABLE connections DROP CONSTRAINT IF EXISTS uq_provider_alias")

    with op.batch_alter_table("workspaces") as batch:
        batch.add_column(sa.Column("owner_user_id", sa.String(length=64), nullable=True))
        batch.create_foreign_key(
            "fk_workspaces_owner_user_id", "users", ["owner_user_id"], ["id"], ondelete="CASCADE"
        )
        batch.create_index("ix_workspaces_owner_user_id", ["owner_user_id"])

    with op.batch_alter_table("connections") as batch:
        if bind.dialect.name == "sqlite":
            batch.drop_constraint("uq_provider_alias", type_="unique")
        batch.add_column(sa.Column("owner_user_id", sa.String(length=64), nullable=True))
        batch.create_foreign_key(
            "fk_connections_owner_user_id", "users", ["owner_user_id"], ["id"], ondelete="CASCADE"
        )
        batch.create_index("ix_connections_owner_user_id", ["owner_user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    with op.batch_alter_table("connections") as batch:
        batch.drop_index("ix_connections_owner_user_id")
        batch.drop_constraint("fk_connections_owner_user_id", type_="foreignkey")
        batch.drop_column("owner_user_id")
        if bind.dialect.name == "sqlite":
            batch.create_unique_constraint("uq_provider_alias", ["provider_id", "account_alias"])

    with op.batch_alter_table("workspaces") as batch:
        batch.drop_index("ix_workspaces_owner_user_id")
        batch.drop_constraint("fk_workspaces_owner_user_id", type_="foreignkey")
        batch.drop_column("owner_user_id")

    if bind.dialect.name == "postgresql":
        op.create_unique_constraint("uq_provider_alias", "connections", ["provider_id", "account_alias"])
        op.create_unique_constraint("workspaces_name_key", "workspaces", ["name"])
        op.create_unique_constraint("workspaces_slug_key", "workspaces", ["slug"])

    op.drop_table("encrypted_secrets")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
