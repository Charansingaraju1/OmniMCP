"""Custom MCP JSON config import validation tests."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.schemas.api import CustomMcpImportRequest, WorkspaceCreate
from app.services.connection_registry import ConnectionRegistry
from app.services.workspace_manager import WorkspaceManager


async def test_import_validates_and_strips_inline_secrets(db: Session) -> None:
    ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="Tools"))
    raw = json.dumps(
        {
            "mcpServers": {
                "safe_http": {"serverUrl": "https://mcp.example.com/mcp"},
                "unsafe_http": {"serverUrl": "http://evil.example.com/mcp"},
                "blocked_shell": {"command": "cmd.exe", "args": ["/c", "dir"]},
                "local_unapproved": {
                    "command": "python",
                    "args": ["my_server.py"],
                    "env": {"API_KEY": "secret-should-not-persist"},
                },
            }
        }
    )
    reg = ConnectionRegistry()
    preview = await reg.import_custom_mcp(
        db,
        CustomMcpImportRequest(json_config=raw, workspace_id=ws.id, dry_run=True),
    )
    by_name = {s["name"]: s for s in preview["servers"]}
    assert by_name["safe_http"]["valid"] is True
    assert by_name["unsafe_http"]["valid"] is False
    assert by_name["blocked_shell"]["valid"] is False
    assert by_name["local_unapproved"]["valid"] is True
    # Inline secret converted to env:API_KEY reference
    assert by_name["local_unapproved"]["env_refs"]["API_KEY"] == "env:API_KEY"
    assert "secret-should-not-persist" not in json.dumps(preview)

    # Importing unapproved stdio saves without running
    imported = await reg.import_custom_mcp(
        db,
        CustomMcpImportRequest(
            json_config=json.dumps({"mcpServers": {"local_unapproved": {"command": "python", "args": ["my_server.py"]}}}),
            workspace_id=ws.id,
            user_approved_command=False,
            dry_run=False,
        ),
    )
    assert len(imported["imported"]) == 1
    assert imported["imported"][0]["user_approved_command"] is False
    assert imported["imported"][0]["status"] == "warning"
