"""Multi-workspace, multi-account isolation, lifecycle, and namespacing tests."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.core.errors import AuthExpiredError, ConflictError, ValidationError
from app.db.models import ActivityLog
from app.schemas.api import ConnectionCreate, WorkspaceCreate, WorkspaceUpdate
from app.services.connection_registry import ConnectionRegistry
from app.services.credential_vault import InMemoryVault
from app.services.tool_discovery import build_namespaced_tool_name
from app.services.tool_router import ToolRouter
from app.services.workspace_manager import WorkspaceManager


def test_workspace_crud_and_delete_guard(db: Session) -> None:
    mgr = WorkspaceManager()
    ws = mgr.create_workspace(db, WorkspaceCreate(name="College"))
    renamed = mgr.update_workspace(db, ws.id, WorkspaceUpdate(name="University"))
    assert renamed.name == "University"
    with pytest.raises(ConflictError):
        mgr.create_workspace(db, WorkspaceCreate(name="University"))
    mgr.delete_workspace(db, ws.id)
    assert mgr.list_workspaces(db) == []


async def test_multi_account_gmail_isolation_and_reconnect(db: Session, vault: InMemoryVault) -> None:
    ws_mgr = WorkspaceManager()
    personal = ws_mgr.create_workspace(db, WorkspaceCreate(name="Personal"))
    college = ws_mgr.create_workspace(db, WorkspaceCreate(name="College"))
    sheetman = ws_mgr.create_workspace(db, WorkspaceCreate(name="Sheetman"))

    reg = ConnectionRegistry()
    c_personal = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="gmail_mock",
            workspace_id=personal.id,
            display_name="Personal Gmail",
            account_alias="personal",
        ),
    )
    c_college = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="gmail_mock",
            workspace_id=college.id,
            display_name="College Gmail",
            account_alias="college",
        ),
    )
    c_expired = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="gmail_mock",
            workspace_id=sheetman.id,
            display_name="Sheetman Gmail",
            account_alias="sheetman",
            mock_initial_auth_state="expired",
        ),
    )

    # Duplicate alias rejected
    with pytest.raises(ConflictError):
        await reg.create_connection(
            db,
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=personal.id,
                display_name="Dup",
                account_alias="personal",
            ),
        )

    router = ToolRouter()
    # Expired account fails cleanly
    with pytest.raises(AuthExpiredError):
        await router.invoke(
            db,
            connection_id=c_expired.id,
            tool_name="search_emails",
            arguments={"query": "budget"},
        )

    # Sibling accounts remain completely healthy and return distinct data
    res_p = await router.invoke(
        db, connection_id=c_personal.id, tool_name="search_emails", arguments={"query": "internship"}
    )
    res_c = await router.invoke(
        db, connection_id=c_college.id, tool_name="search_emails", arguments={"query": "placement"}
    )
    assert res_p["data"]["count"] == 1
    assert res_c["data"]["count"] == 1
    assert "Monthly" not in str(res_c["data"])

    # Reconnecting expired account fixes only it
    reconnected = await reg.reconnect_connection(db, c_expired.id)
    assert reconnected.status == "healthy"
    res_s = await router.invoke(
        db, connection_id=c_expired.id, tool_name="search_emails", arguments={"query": "budget"}
    )
    assert res_s["data"]["count"] == 1

    # Removing one connection deletes only its vault entry
    reg.remove_connection(db, c_expired.id)
    assert not vault.exists(c_expired.credential_ref)
    assert vault.exists(c_personal.credential_ref)
    assert vault.exists(c_college.credential_ref)


async def test_planned_provider_cannot_be_created_in_phase1(db: Session) -> None:
    ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="Personal"))
    with pytest.raises(ValidationError):
        await ConnectionRegistry().create_connection(
            db,
            ConnectionCreate(
                provider_id="outlook",
                workspace_id=ws.id,
                display_name="Outlook",
                account_alias="real",
            ),
        )


def test_namespaced_tool_collision_prevention_and_length_cap() -> None:
    taken: set[str] = set()
    n1 = build_namespaced_tool_name(
        provider_id="gmail_mock",
        account_alias="personal",
        raw_tool_name="search_emails",
        connection_id="conn_1",
        taken=taken,
    )
    taken.add(n1)
    n2 = build_namespaced_tool_name(
        provider_id="gmail_mock",
        account_alias="personal",
        raw_tool_name="search_emails",
        connection_id="conn_2",
        taken=taken,
    )
    assert n1 == "gmail_personal_search_emails"
    assert n2 != n1
    assert len(n2) <= 64

    long_name = build_namespaced_tool_name(
        provider_id="custom_mcp",
        account_alias="very_long_business_account_alias_name",
        raw_tool_name="super_verbose_external_workflow_action_identifier_name",
        connection_id="conn_long",
        taken=set(),
    )
    assert len(long_name) <= 64


async def test_set_credential_stores_only_in_vault_and_redacts_logs(
    db: Session, vault: InMemoryVault
) -> None:
    ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="VaultTest"))
    reg = ConnectionRegistry()
    conn = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="gmail_mock",
            workspace_id=ws.id,
            display_name="Vault Gmail",
            account_alias="vault_user",
        ),
    )
    secret_value = "test-only-dummy-value-987654"
    updated = reg.set_credential(db, conn.id, secret_value, label="api_token")

    assert updated.has_credential is True
    assert secret_value not in updated.model_dump_json()
    assert updated.config_json["credential_hint"] == "OS vault · ••••7654"
    stored = vault.get(conn.credential_ref)
    assert stored is not None and stored["secret"] == secret_value

    logs = list(db.query(ActivityLog).all())
    assert all(secret_value not in (row.summary or "") for row in logs)
    with pytest.raises(ValidationError):
        reg.set_credential(db, conn.id, "   ")
