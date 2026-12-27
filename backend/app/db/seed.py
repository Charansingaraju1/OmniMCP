"""Idempotent DB initialization and clearly labeled synthetic Phase 1 demo seed."""

from __future__ import annotations

import contextlib
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, get_settings
from app.db import base as db_base
from app.db.models import Connection, Workspace
from app.schemas.api import ConnectionCreate, WorkspaceCreate
from app.services.connection_registry import ConnectionRegistry
from app.services.provider_registry import ProviderRegistry
from app.services.workspace_manager import WorkspaceManager


@contextlib.contextmanager
def _init_lock() -> Iterator[None]:
    """Serialize cold-start DB init across concurrent Antigravity stdio processes."""
    db_file = get_settings().db_file_path
    if db_file is None:
        yield
        return
    db_file.parent.mkdir(parents=True, exist_ok=True)
    lock_path = db_file.with_suffix(db_file.suffix + ".init.lock")
    fd: int | None = None
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii"))
            break
        except FileExistsError:
            # Recover from a stale lock left behind by a crashed cold start.
            try:
                if time.time() - lock_path.stat().st_mtime > 15.0:
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            time.sleep(0.05)
    try:
        yield
    finally:
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)
            with contextlib.suppress(OSError):
                lock_path.unlink(missing_ok=True)


def _ensure_tables() -> None:
    # Alembic manages schema in production; create_all keeps first local run seamless.
    db_base.Base.metadata.create_all(bind=db_base.engine)


async def ensure_initialized(db: Session, *, seed_demo: bool | None = None) -> None:
    """Sync provider catalog and optionally seed clearly labeled mock Phase 1 accounts."""
    with _init_lock():
        _ensure_tables()
        providers = ProviderRegistry()
        providers.sync_catalog(db)

        should_seed = get_settings().seed_demo_data if seed_demo is None else seed_demo
        if not should_seed:
            return

        ws_count = int(db.scalar(select(func.count(Workspace.id))) or 0)
        conn_count = int(db.scalar(select(func.count(Connection.id))) or 0)
        if ws_count > 0 or conn_count > 0:
            return

        await _seed_demo_data(db, providers)


async def _seed_demo_data(db: Session, providers: ProviderRegistry) -> None:

    ws_mgr = WorkspaceManager()
    conn_reg = ConnectionRegistry(provider_registry=providers)

    personal = ws_mgr.create_workspace(
        db,
        WorkspaceCreate(
            name="Personal",
            description="Personal email, expenses, and side-project repositories.",
            color="indigo",
            default_write_policy="approval_required",
        ),
    )
    college = ws_mgr.create_workspace(
        db,
        WorkspaceCreate(
            name="College",
            description="University placement emails, coursework, and DBMS/lab Drive files.",
            color="emerald",
            default_write_policy="approval_required",
        ),
    )
    sheetman = ws_mgr.create_workspace(
        db,
        WorkspaceCreate(
            name="Sheetman",
            description="Spreadsheet templates business inbox and Zapier automations.",
            color="amber",
            default_write_policy="approval_required",
        ),
    )
    affiliate = ws_mgr.create_workspace(
        db,
        WorkspaceCreate(
            name="Affiliate Marketing",
            description="Partner commission alerts and campaign automation workflows.",
            color="rose",
            default_write_policy="approval_required",
        ),
    )

    mock_zapier_script = str(
        (Path(BACKEND_DIR) / "mock_mcp_servers" / "mock_zapier_stdio.py").resolve()
    )

    demo_connections: list[tuple[ConnectionCreate, bool]] = [
        (
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=personal.id,
                display_name="Account 1 — Gmail (Mock)",
                account_alias="personal",
                account_identity="account1@example.invalid",
                permission_mode="approval_required",
                granted_permissions=["gmail.readonly", "gmail.send (approval)"],
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=college.id,
                display_name="Account 2 — Gmail (Mock)",
                account_alias="college",
                account_identity="account2@example.invalid",
                permission_mode="read_only",
                granted_permissions=["gmail.readonly"],
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=sheetman.id,
                display_name="Account 3 — Gmail (Mock)",
                account_alias="sheetman",
                account_identity="account3@example.invalid",
                permission_mode="read_only",
                granted_permissions=["gmail.readonly"],
                mock_initial_auth_state="expired",
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=affiliate.id,
                display_name="Account 4 — Gmail (Mock)",
                account_alias="affiliate",
                account_identity="account4@example.invalid",
                permission_mode="read_only",
                granted_permissions=["gmail.readonly"],
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="gdrive_mock",
                workspace_id=college.id,
                display_name="Account 2 — Google Drive (Mock)",
                account_alias="college",
                account_identity="account2@example.invalid",
                permission_mode="approval_required",
                granted_permissions=["drive.readonly", "drive.file (approval)"],
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="github_mock",
                workspace_id=personal.id,
                display_name="Account 5 — GitHub (Mock)",
                account_alias="personal",
                account_identity="account5@example.invalid",
                permission_mode="read_only",
                granted_permissions=["repo:read"],
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="zapier_mcp",
                workspace_id=sheetman.id,
                display_name="Account 3 — Zapier (Mock MCP stdio)",
                account_alias="sheetman",
                account_identity="account3@example.invalid",
                transport_type="stdio",
                auth_method="mock_mcp_stdio",
                command=sys.executable,
                args=[mock_zapier_script, "--account", "sheetman"],
                env_refs={"PYTHONPATH": str(BACKEND_DIR), "PYTHONUNBUFFERED": "1"},
                permission_mode="approval_required",
                granted_permissions=["mcp:tools:read", "mcp:tools:write (approval)"],
                user_approved_command=True,
            ),
            True,
        ),
        (
            ConnectionCreate(
                provider_id="zapier_mcp",
                workspace_id=affiliate.id,
                display_name="Account 4 — Zapier (Mock MCP stdio)",
                account_alias="affiliate",
                account_identity="account4@example.invalid",
                transport_type="stdio",
                auth_method="mock_mcp_stdio",
                command=sys.executable,
                args=[mock_zapier_script, "--account", "affiliate"],
                env_refs={"PYTHONPATH": str(BACKEND_DIR), "PYTHONUNBUFFERED": "1"},
                permission_mode="read_only",
                granted_permissions=["mcp:tools:read"],
                user_approved_command=True,
            ),
            True,
        ),
    ]

    for payload, is_mock in demo_connections:
        await conn_reg.create_connection(
            db, payload, actor="phase1_seed", is_mock_override=is_mock
        )
