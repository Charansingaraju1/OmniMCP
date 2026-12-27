"""End-to-end MCP protocol integration tests (real stdio + real Streamable HTTP mock servers)."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import BACKEND_DIR
from app.schemas.api import ConnectionCreate, WorkspaceCreate
from app.services.connection_registry import ConnectionRegistry
from app.services.mcp_server import create_relayvault_mcp_server
from app.services.workspace_manager import WorkspaceManager


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def test_downstream_mock_zapier_stdio_and_gateway_dynamic_discovery(
    db_session_factory: sessionmaker[Session],
) -> None:
    mock_zapier = str((Path(BACKEND_DIR) / "mock_mcp_servers" / "mock_zapier_stdio.py").resolve())
    with db_session_factory() as db:
        ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="Sheetman"))
        reg = ConnectionRegistry()
        zap_sheetman = await reg.create_connection(
            db,
            ConnectionCreate(
                provider_id="zapier_mcp",
                workspace_id=ws.id,
                display_name="Sheetman Zapier",
                account_alias="sheetman",
                transport_type="stdio",
                command=sys.executable,
                args=[mock_zapier, "--account", "sheetman"],
                env_refs={"PYTHONPATH": str(BACKEND_DIR), "PYTHONUNBUFFERED": "1"},
                permission_mode="approval_required",
                user_approved_command=True,
            ),
        )
        assert zap_sheetman.status == "healthy"
        assert zap_sheetman.tool_count >= 2

        # Invoke through RelayVault's MCP Server handlers directly
        mcp_server = create_relayvault_mcp_server(session_factory=db_session_factory)
        list_handler = mcp_server.request_handlers[
            __import__("mcp.types", fromlist=["ListToolsRequest"]).ListToolsRequest
        ]
        call_handler = mcp_server.request_handlers[
            __import__("mcp.types", fromlist=["CallToolRequest"]).CallToolRequest
        ]
        types_mod = __import__("mcp.types", fromlist=["ListToolsRequest", "CallToolRequest", "CallToolRequestParams"])

        listed = await list_handler(types_mod.ListToolsRequest())
        tool_names = [t.name for t in listed.root.tools]
        assert "list_connections" in tool_names
        assert "invoke_connection_tool" in tool_names
        # CRITICAL SECURITY CHECK: AI clients must NEVER see an approve_action tool!
        assert not any("approve_action" in n for n in tool_names)
        assert "zapier_sheetman_list_zaps" in tool_names

        # Add a NEW account dynamically without recreating mcp_server!
        await reg.create_connection(
            db,
            ConnectionCreate(
                provider_id="gmail_mock",
                workspace_id=ws.id,
                display_name="Sheetman Gmail",
                account_alias="sheetman",
            ),
        )
        listed_after = await list_handler(types_mod.ListToolsRequest())
        names_after = [t.name for t in listed_after.root.tools]
        assert "gmail_sheetman_search_emails" in names_after

        # Credentials must never appear in list_connections
        conn_res = await call_handler(
            types_mod.CallToolRequest(
                params=types_mod.CallToolRequestParams(name="list_connections", arguments={})
            )
        )
        text = conn_res.root.content[0].text
        assert "synthetic-mock-" not in text
        assert "access_token" not in text

        # Execute real downstream stdio MCP tool via RelayVault gateway
        zap_res = await call_handler(
            types_mod.CallToolRequest(
                params=types_mod.CallToolRequestParams(
                    name="zapier_sheetman_list_zaps", arguments={}
                )
            )
        )
        parsed = json.loads(zap_res.root.content[0].text)
        assert parsed["trust_boundary"] == "untrusted_external_data"
        assert "Sheetman Lead" in json.dumps(parsed["data"])


async def test_downstream_mock_notes_streamable_http(db: Session) -> None:
    port = _free_port()
    script = str((Path(BACKEND_DIR) / "mock_mcp_servers" / "mock_notes_http.py").resolve())
    proc = subprocess.Popen(
        [sys.executable, script, "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(BACKEND_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait until local server binds
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)

        ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="College"))
        reg = ConnectionRegistry()
        conn = await reg.create_connection(
            db,
            ConnectionCreate(
                provider_id="custom_mcp",
                workspace_id=ws.id,
                display_name="Mock Notes HTTP",
                account_alias="notes_http",
                transport_type="streamable_http",
                server_url=f"http://127.0.0.1:{port}/mcp",
                permission_mode="read_only",
            ),
        )
        assert conn.status == "healthy"
        assert conn.tool_count == 1

        from app.services.tool_router import ToolRouter

        res = await ToolRouter().invoke(
            db, connection_id=conn.id, tool_name="list_notes", arguments={"topic": "security"}
        )
        assert "Bound approval hashes" in json.dumps(res["data"])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


async def test_relayvault_http_mcp_endpoint_route(db_session_factory: sessionmaker[Session]) -> None:
    """Ensure /mcp accepts Streamable HTTP POST even with SPA catch-all mounted."""
    import threading

    import uvicorn
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    from app.main import create_app

    port = _free_port()
    app = create_app(seed_demo=False, enable_mcp_http=True)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10.0
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        async with (
            streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (r, w, _sid),
            ClientSession(r, w) as session,
        ):
            await session.initialize()
            listed = await session.list_tools()
            names = [t.name for t in listed.tools]
            assert "list_connections" in names
            assert not any("approve_action" in n for n in names)
    finally:
        server.should_exit = True
        thread.join(timeout=5)
