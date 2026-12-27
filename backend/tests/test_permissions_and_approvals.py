"""Permission engine, bound single-use approvals, ambiguity refusal, and rate limit tests."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.core.errors import (
    AmbiguousAccountError,
    ApprovalRequiredError,
    PermissionDeniedError,
    RateLimitedError,
)
from app.core.rate_limit import ConnectionRateLimiter
from app.schemas.api import ConnectionCreate, WorkspaceCreate
from app.services.connection_registry import ConnectionRegistry
from app.services.permission_engine import PermissionEngine
from app.services.tool_router import ToolRouter
from app.services.workspace_manager import WorkspaceManager


async def test_bound_single_use_approval_lifecycle(db: Session) -> None:
    ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="Personal"))
    reg = ConnectionRegistry()
    conn_ro = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="gmail_mock",
            workspace_id=ws.id,
            display_name="ReadOnly Gmail",
            account_alias="ro",
            permission_mode="read_only",
        ),
    )
    conn_rw = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="gmail_mock",
            workspace_id=ws.id,
            display_name="Personal Gmail",
            account_alias="personal",
            permission_mode="approval_required",
        ),
    )
    router = ToolRouter(rate_limiter=ConnectionRateLimiter(100))

    # Ambiguous raw tool name MUST refuse instead of guessing
    with pytest.raises(AmbiguousAccountError):
        await router.invoke(db, tool_name="search_emails", arguments={"query": "x"})

    # Read-only connection blocks sensitive send_email immediately
    with pytest.raises(PermissionDeniedError):
        await router.invoke(
            db,
            connection_id=conn_ro.id,
            tool_name="send_email",
            arguments={"to": "a@example.invalid", "subject": "Hi", "body": "Test"},
        )

    # Approval-required blocks and creates ApprovalRequest bound to exact params
    args = {"to": "a@example.invalid", "subject": "Hi", "body": "Hello"}
    with pytest.raises(ApprovalRequiredError) as exc_info:
        await router.invoke(db, connection_id=conn_rw.id, tool_name="send_email", arguments=args)
    approval_id = str(exc_info.value.details["approval_id"])

    # Using unapproved ID fails
    with pytest.raises(ApprovalRequiredError):
        await router.invoke(
            db,
            connection_id=conn_rw.id,
            tool_name="send_email",
            arguments=args,
            approval_id=approval_id,
        )

    # Human approves
    PermissionEngine().decide(db, approval_id, "approved")

    # Tampered parameters MUST fail approval binding check!
    with pytest.raises(ApprovalRequiredError):
        await router.invoke(
            db,
            connection_id=conn_rw.id,
            tool_name="send_email",
            arguments={"to": "attacker@example.invalid", "subject": "Hi", "body": "Hello"},
            approval_id=approval_id,
        )

    # Exact matching args succeed once
    res = await router.invoke(
        db,
        connection_id=conn_rw.id,
        tool_name="send_email",
        arguments=args,
        approval_id=approval_id,
    )
    assert res["approval_consumed"] == approval_id
    assert res["data"]["simulated"] is True

    # Replay MUST fail because approval was consumed
    with pytest.raises(ApprovalRequiredError):
        await router.invoke(
            db,
            connection_id=conn_rw.id,
            tool_name="send_email",
            arguments=args,
            approval_id=approval_id,
        )


async def test_per_connection_rate_limit(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RELAYVAULT_RATE_LIMIT_PER_MINUTE", "2")
    from app.core.config import reset_settings_cache

    reset_settings_cache()
    try:
        ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="College"))
        conn = await ConnectionRegistry().create_connection(
            db,
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=ws.id,
                display_name="College Gmail",
                account_alias="college",
            ),
        )
        router = ToolRouter(rate_limiter=ConnectionRateLimiter(2))
        await router.invoke(db, connection_id=conn.id, tool_name="search_emails", arguments={"query": "a"})
        await router.invoke(db, connection_id=conn.id, tool_name="search_emails", arguments={"query": "b"})
        with pytest.raises(RateLimitedError):
            await router.invoke(db, connection_id=conn.id, tool_name="search_emails", arguments={"query": "c"})
    finally:
        reset_settings_cache()
